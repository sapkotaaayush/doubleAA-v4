"""
History routes — v4.

Schema change: submissions now contain sub_answers (array) instead of a single
student_answer string. The list/detail endpoints are backward-compatible —
old entries that have student_answer but not sub_answers are still readable.
"""

from __future__ import annotations

from typing import Any, Dict, List

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel

from auth import get_current_user
from db import get_db


router = APIRouter(prefix="/history", tags=["history"])


class HistorySummary(BaseModel):
    id: str
    title: str
    pdf_filename: str
    created_at: str
    question_count: int
    average_score: float


class HistoryDetail(HistorySummary):
    submissions: List[Dict[str, Any]]


def _serialize_summary(doc: Dict[str, Any]) -> HistorySummary:
    return HistorySummary(
        id=str(doc["_id"]),
        title=doc.get("title") or doc.get("pdf_filename") or "Untitled",
        pdf_filename=doc.get("pdf_filename") or "",
        created_at=doc["created_at"].isoformat(),
        question_count=doc.get("question_count", 0),
        average_score=float(doc.get("average_score", 0.0)),
    )


@router.get("", response_model=List[HistorySummary])
async def list_history(
    user: Dict[str, Any] = Depends(get_current_user),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> List[HistorySummary]:
    db = get_db()
    cursor = (
        db.history.find(
            {"user_id": user["_id"]},
            projection={
                "title": 1, "pdf_filename": 1, "created_at": 1,
                "question_count": 1, "average_score": 1,
            },
        )
        .sort("created_at", -1)
        .skip(offset)
        .limit(limit)
    )
    docs = await cursor.to_list(length=limit)
    return [_serialize_summary(d) for d in docs]


@router.get("/{history_id}", response_model=HistoryDetail)
async def get_history(
    history_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
) -> HistoryDetail:
    try:
        oid = ObjectId(history_id)
    except InvalidId:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    db = get_db()
    doc = await db.history.find_one({"_id": oid, "user_id": user["_id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    summary = _serialize_summary(doc)
    return HistoryDetail(**summary.model_dump(), submissions=doc.get("submissions", []))


@router.delete("/{history_id}")
async def delete_history(
    history_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        oid = ObjectId(history_id)
    except InvalidId:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    db = get_db()
    result = await db.history.delete_one({"_id": oid, "user_id": user["_id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return Response(status_code=204)
