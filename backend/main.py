"""
FastAPI application — v4.

New in v4 vs v3:
  - /extract-questions returns sub_questions per question (split by intent)
  - /analyze accepts sub_answers per question, scores each sub independently
  - ModelAnswerService generates reference answers via Ollama when none provided
  - LexicalDiversity modifier applied globally to each sub-answer score
  - Per-intent weight profiles (scorer.py) replace the flat weight dict
  - recall intent added to structure engine
  - Feedback suppresses zero-weight parameters
  - History stores sub_answers with model_answer provenance
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from auth import get_current_user
from db import connect, disconnect, ensure_indexes, get_db
from engines import (
    CompletenessEngine,
    ContradictionEngine,
    GrammarEngine,
    KeywordEngine,
    OriginalityEngine,
    ReadabilityEngine,
    ReasoningEngine,
    SemanticEngine,
    StructureEngine,
)
from feedback_generator import generate_feedback
from lexical_diversity import diversity_modifier
from model_answer_service import resolve_model_answer
from pdf_parser import parse_pdf
from question_extractor import extract_questions
from question_splitter import SubQuestion, split_question
from routes_auth import router as auth_router
from routes_history import router as history_router
from scorer import COMPONENT_LABELS, compute_final_score, grade_letter


load_dotenv()

_engines: Dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect()
    await ensure_indexes()

    _engines["semantic"]     = SemanticEngine()
    _engines["completeness"] = CompletenessEngine(_engines["semantic"])
    _engines["originality"]  = OriginalityEngine(_engines["semantic"])
    _engines["keyword"]      = KeywordEngine()
    _engines["grammar"]      = GrammarEngine()
    _engines["contradiction"]= ContradictionEngine()
    _engines["reasoning"]    = ReasoningEngine()
    _engines["structure"]    = StructureEngine()
    _engines["readability"]  = ReadabilityEngine()

    yield

    _engines["grammar"].close()
    _engines.clear()
    await disconnect()


app = FastAPI(title="Answer Analyzer", version="4.0.0", lifespan=lifespan)


def _allowed_origins() -> List[str]:
    raw = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [o.strip() for o in raw.split(",") if o.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(history_router)


# ─────────────────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────────────────

class SubQuestionOut(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    id: str
    text: str
    intent: str


class QuestionOut(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    id: str
    text: str
    model_answer: Optional[str] = None
    sub_questions: List[SubQuestionOut] = []


class SubAnswerIn(BaseModel):
    sub_question_id: str
    sub_question_text: str
    intent: str
    student_answer: str = Field(max_length=20000)
    model_answer: Optional[str] = Field(default=None, max_length=20000)
    # model_answer_from_pdf is populated by the frontend from the extraction response
    model_answer_from_pdf: Optional[str] = Field(default=None, max_length=20000)


class SubmissionIn(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    question_id: str
    question_text: str = Field(max_length=5000)
    sub_answers: List[SubAnswerIn] = Field(min_length=1, max_length=20)


class AnalyzeRequest(BaseModel):
    submissions: List[SubmissionIn] = Field(min_length=1, max_length=50)
    pdf_filename: Optional[str] = Field(default=None, max_length=200)
    title: Optional[str] = Field(default=None, max_length=200)


class SubAnswerResult(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    sub_question_id: str
    sub_question_text: str
    intent: str
    student_answer: str
    model_answer: Optional[str] = None
    model_answer_source: str = "unavailable"
    model_answer_model: Optional[str] = None
    final_score: float
    grade: str
    diversity_modifier: float
    components: Dict[str, float]
    weights_used: Dict[str, float]
    component_labels: Dict[str, str]
    feedback: Dict[str, Any]


class QuestionResult(BaseModel):
    question_id: str
    question_text: str
    sub_results: List[SubAnswerResult]
    combined_score: float
    grade: str


class AnalyzeResponse(BaseModel):
    history_id: str
    results: List[QuestionResult]


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/extract-questions", response_model=List[QuestionOut])
async def extract_questions_endpoint(
    file: UploadFile = File(...),
) -> List[QuestionOut]:
    if file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="File must be a PDF.")
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        parsed = parse_pdf(raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse PDF: {exc}")

    questions = extract_questions(parsed.full_text)
    if not questions:
        raise HTTPException(
            status_code=422,
            detail="No questions detected in the PDF. Check formatting.",
        )

    out = []
    for q in questions:
        subs = split_question(q.id, q.text)
        out.append(
            QuestionOut(
                id=q.id,
                text=q.text,
                model_answer=q.model_answer,
                sub_questions=[
                    SubQuestionOut(id=s.id, text=s.text, intent=s.intent)
                    for s in subs
                ],
            )
        )
    return out


async def _score_sub_answer(sub: SubAnswerIn) -> SubAnswerResult:
    """Run all engines over a single sub-answer and return a complete result."""
    student = sub.student_answer or ""
    intent  = sub.intent or "explain"

    # 1. Resolve model answer
    ma_info = await resolve_model_answer(
        sub_question_text=sub.sub_question_text,
        intent=intent,
        user_provided=sub.model_answer,
        from_pdf=sub.model_answer_from_pdf,
    )
    model = ma_info["text"] or ""

    # 2. Run engines
    semantic_out      = _engines["semantic"].score(student, model, sub.sub_question_text)
    completeness_out  = _engines["completeness"].score(student, model, sub.sub_question_text)
    originality_out   = _engines["originality"].score(student, model, sub.sub_question_text)
    keyword_out       = _engines["keyword"].score(student, model, sub.sub_question_text)
    grammar_out       = _engines["grammar"].score(student, model, sub.sub_question_text)
    contradiction_out = _engines["contradiction"].score(student, model, sub.sub_question_text)
    reasoning_out     = _engines["reasoning"].score(student, model, sub.sub_question_text)
    structure_out     = _engines["structure"].score(student, model, sub.sub_question_text)
    readability_out   = _engines["readability"].score(student, model, sub.sub_question_text)

    components = {
        "semantic":     semantic_out["similarity"],
        "completeness": completeness_out["completeness"],
        "reasoning":    reasoning_out["reasoning_score"],
        "originality":  originality_out["originality"],
        "consistency":  contradiction_out["score"],
        "keyword":      keyword_out["coverage"],
        "question_fit": structure_out["fit_score"],
        "grammar":      grammar_out["score"],
        "redundancy":   originality_out["redundancy_score"],
        "relevance":    semantic_out["relevance"],
        "readability":  readability_out["readability_score"],
        "example":      keyword_out["example_score"],
    }

    # 3. Compute score with intent-specific weights
    scoring = compute_final_score(components, intent)

    # 4. Apply lexical diversity modifier
    div_info = diversity_modifier(student)
    raw_score = scoring["final_score"]
    final_score = round(raw_score * div_info["modifier"], 1)

    # 5. Generate feedback (only for active parameters)
    engine_outputs = {
        "semantic": semantic_out, "completeness": completeness_out,
        "originality": originality_out, "keyword": keyword_out,
        "grammar": grammar_out, "contradiction": contradiction_out,
        "reasoning": reasoning_out, "structure": structure_out,
        "readability": readability_out,
    }
    feedback = generate_feedback(
        engine_outputs=engine_outputs,
        components=scoring["components"],
        weights_used=scoring["weights_used"],
        final_score=final_score,
        intent=intent,
        model_answer_info=ma_info,
        diversity_info=div_info if div_info["penalized"] else None,
    )

    return SubAnswerResult(
        sub_question_id=sub.sub_question_id,
        sub_question_text=sub.sub_question_text,
        intent=intent,
        student_answer=student,
        model_answer=ma_info["text"],
        model_answer_source=ma_info["source"],
        model_answer_model=ma_info.get("model"),
        final_score=final_score,
        grade=grade_letter(final_score),
        diversity_modifier=div_info["modifier"],
        components=scoring["components"],
        weights_used=scoring["weights_used"],
        component_labels={k: COMPONENT_LABELS[k] for k in scoring["components"]},
        feedback=feedback,
    )


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(
    body: AnalyzeRequest,
    user: Dict[str, Any] = Depends(get_current_user),
) -> AnalyzeResponse:
    results: List[QuestionResult] = []

    for submission in body.submissions:
        sub_results = []
        for sub_answer in submission.sub_answers:
            sub_result = await _score_sub_answer(sub_answer)
            sub_results.append(sub_result)

        # Combined score = average of sub-results (equal weight per sub-question)
        combined = sum(r.final_score for r in sub_results) / max(1, len(sub_results))
        results.append(
            QuestionResult(
                question_id=submission.question_id,
                question_text=submission.question_text,
                sub_results=sub_results,
                combined_score=round(combined, 1),
                grade=grade_letter(combined),
            )
        )

    # Persist to history
    avg = sum(r.combined_score for r in results) / max(1, len(results))
    title = (body.title or body.pdf_filename or "Untitled analysis").strip()
    db = get_db()
    history_doc = {
        "user_id": user["_id"],
        "title": title,
        "pdf_filename": body.pdf_filename or "",
        "created_at": datetime.now(tz=timezone.utc),
        "question_count": len(results),
        "average_score": round(avg, 1),
        "submissions": [r.model_dump() for r in results],
        "schema_version": 4,
    }
    insert = await db.history.insert_one(history_doc)
    return AnalyzeResponse(history_id=str(insert.inserted_id), results=results)
