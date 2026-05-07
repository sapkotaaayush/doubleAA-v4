"""
Model answer generation service.

For each sub-question, determines the best available reference answer through
a priority chain:

  1. instructor-provided  — user typed one into the frontend
  2. from-pdf             — PDF contained an embedded Answer: block
  3. ai-generated         — Ollama llama3.2 generates one
  4. unavailable          — Ollama not running; affected parameters are flagged

The generated answer uses an intent-aware system prompt so the shape of the
reference answer matches what the student is being scored against:

  list     → plain enumerated list, no prose
  recall   → structured factual summary of all components/methods/stages
  define   → concise 2-3 sentence definition
  explain  → detailed explanation with how/why and an example
  compare  → balanced treatment of both subjects with explicit contrast markers
  analyze  → reasoned argument with supporting claims
  demonstrate → step-by-step or code example

Results are cached in memory by (sub_question_text_hash, intent) so repeated
calls for the same sub-question in the same server session don't cost extra
Ollama inference time.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# In-memory cache  { cache_key → answer_text }
# ─────────────────────────────────────────────────────────────────────────────

_cache: Dict[str, str] = {}


def _cache_key(text: str, intent: str) -> str:
    raw = f"{intent}::{text.strip().lower()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────────────────────
# Intent-aware system prompts
# ─────────────────────────────────────────────────────────────────────────────

_SYSTEM_PROMPTS: Dict[str, str] = {
    "list": (
        "You are an academic answer key. The question asks for a list. "
        "Respond with a concise, complete enumerated list of all the relevant items. "
        "Use numbered or bulleted format. Do NOT add prose paragraphs, explanations, "
        "or reasoning. Just the list items."
    ),
    "recall": (
        "You are an academic answer key. The question asks about a specific technical "
        "concept, interface, architecture, or API. Respond with a complete, factual, "
        "structured summary covering all standard components, methods, stages, or "
        "elements. Be thorough — include every item a student would be expected to know. "
        "Keep descriptions brief per item (one line each). No opinions or analysis."
    ),
    "define": (
        "You are an academic answer key. The question asks for a definition. "
        "Respond with a precise, clear definition in 2-4 sentences. Cover the core "
        "concept, its purpose, and how it differs from related concepts if relevant. "
        "No lengthy examples unless the question specifically asks for one."
    ),
    "explain": (
        "You are an academic answer key. The question asks for an explanation. "
        "Respond with a clear, well-structured explanation covering: what it is, "
        "how it works, why it matters, and at least one concrete example. "
        "Use clear reasoning markers (because, therefore, this means that). "
        "Length: 100-200 words appropriate for a university exam answer."
    ),
    "compare": (
        "You are an academic answer key. The question asks for a comparison. "
        "Respond with a balanced treatment of both subjects. Cover key similarities, "
        "key differences, and the specific context in which each is preferred. "
        "Use explicit contrast markers (whereas, unlike, on the other hand, however). "
        "Present both sides fairly."
    ),
    "analyze": (
        "You are an academic answer key. The question asks for analysis. "
        "Respond with a reasoned argument that presents multiple perspectives, "
        "evaluates trade-offs, and supports claims with evidence or logical reasoning. "
        "Go beyond description — interpret and evaluate."
    ),
    "demonstrate": (
        "You are an academic answer key. The question asks for a program or example. "
        "Respond with a correct, complete code example with brief inline comments "
        "explaining key lines. Follow standard Java conventions."
    ),
}

_DEFAULT_SYSTEM = _SYSTEM_PROMPTS["explain"]


# ─────────────────────────────────────────────────────────────────────────────
# Ollama call
# ─────────────────────────────────────────────────────────────────────────────

async def _generate_via_ollama(question: str, intent: str) -> Optional[str]:
    """
    Call local Ollama with llama3.2 to generate a model answer.
    Returns None if Ollama is not available or the call fails.
    """
    try:
        import ollama  # lazy import — don't crash if not installed
    except ImportError:
        logger.warning("ollama package not installed. Run: pip install ollama")
        return None

    system_prompt = _SYSTEM_PROMPTS.get(intent, _DEFAULT_SYSTEM)

    try:
        response = ollama.chat(
            model="llama3.2",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question},
            ],
            options={
                "temperature": 0.2,   # low temperature for factual accuracy
                "num_predict": 400,   # cap tokens — exam answers don't need to be long
            },
        )
        answer = response["message"]["content"].strip()
        return answer if answer else None
    except Exception as exc:
        logger.warning(f"Ollama call failed: {exc}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

async def resolve_model_answer(
    sub_question_text: str,
    intent: str,
    user_provided: Optional[str] = None,
    from_pdf: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    """
    Priority chain for resolving the model answer for a single sub-question.

    Returns:
      {
        "text": str | None,   # the resolved model answer, or None if unavailable
        "source": str,        # "instructor-provided" | "from-pdf" | "ai-generated" | "unavailable"
        "model": str | None,  # e.g. "llama3.2" for ai-generated, else None
      }
    """
    # 1. Instructor-provided (user typed it into the frontend)
    if user_provided and user_provided.strip():
        return {
            "text": user_provided.strip(),
            "source": "instructor-provided",
            "model": None,
        }

    # 2. Embedded in the PDF
    if from_pdf and from_pdf.strip():
        return {
            "text": from_pdf.strip(),
            "source": "from-pdf",
            "model": None,
        }

    # 3. AI-generated via Ollama (with cache)
    key = _cache_key(sub_question_text, intent)
    if key in _cache:
        return {
            "text": _cache[key],
            "source": "ai-generated",
            "model": "llama3.2 (cached)",
        }

    generated = await _generate_via_ollama(sub_question_text, intent)
    if generated:
        _cache[key] = generated
        return {
            "text": generated,
            "source": "ai-generated",
            "model": "llama3.2",
        }

    # 4. Unavailable
    return {
        "text": None,
        "source": "unavailable",
        "model": None,
    }
