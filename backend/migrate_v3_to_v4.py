"""
Migration script: v3 → v4 history schema.

Run ONCE from the backend directory after installing v4 requirements:

    python migrate_v3_to_v4.py

What it does:
  - Finds all history documents WITHOUT `schema_version: 4`
  - Wraps each submission's single `student_answer` in a sub_answers array
  - Detects the intent for the question text and sets it on the sub-answer
  - Marks the document with `schema_version: 4` so re-runs are idempotent

Safe to run multiple times — already-migrated documents are skipped.
"""

import asyncio
import os
import sys

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB  = os.getenv("MONGO_DB_NAME", "answer_analyzer")


# Inline intent detector so we don't import the full engine stack.
import re

_INTENT_KEYWORDS = [
    ("recall", ["what are the methods", "key methods", "steps", "phases", "stages",
                "components", "layers", "types of", "features of", "architecture",
                "lifecycle", "life cycle"]),
    ("list",   ["list", "enumerate", "name ", "identify", "mention", "what are the"]),
    ("compare",["compare", "contrast", "differentiate", "distinguish", "difference between"]),
    ("define", ["what is ", "what are ", "define", "meaning of"]),
    ("demonstrate", ["write a program", "write a code", "create a", "implement"]),
    ("analyze",["analyze", "evaluate", "examine", "justify", "advantages and disadvantages"]),
    ("explain",["explain", "describe", "discuss", "elaborate", "how does", "short notes"]),
]

def _detect_intent(text: str) -> str:
    t = text.lower()
    for intent, kws in _INTENT_KEYWORDS:
        if any(kw in t for kw in kws):
            return intent
    return "explain"


async def migrate():
    client = AsyncIOMotorClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    db = client[MONGO_DB]

    # Find all documents that are not yet at schema_version 4
    cursor = db.history.find({"schema_version": {"$ne": 4}})
    docs = await cursor.to_list(length=None)

    if not docs:
        print("Nothing to migrate — all documents already at schema v4.")
        client.close()
        return

    print(f"Migrating {len(docs)} document(s)...")
    migrated = 0

    for doc in docs:
        submissions = doc.get("submissions", [])
        new_submissions = []

        for sub in submissions:
            # Already migrated sub (has sub_results key from v4)?
            if "sub_results" in sub:
                new_submissions.append(sub)
                continue

            # v3 shape: { question_id, question, student_answer, model_answer,
            #              final_score, grade, components, feedback, ... }
            q_text       = sub.get("question", "")
            intent       = _detect_intent(q_text)
            student_ans  = sub.get("student_answer", "")
            model_ans    = sub.get("model_answer")
            final_score  = sub.get("final_score", 0.0)
            grade        = sub.get("grade", "F")
            components   = sub.get("components", {})
            weights_used = sub.get("weights_used", {})
            feedback     = sub.get("feedback", {})

            # Wrap into the v4 sub_results structure
            migrated_sub = {
                "question_id":   sub.get("question_id", "q?"),
                "question_text": q_text,
                "combined_score": final_score,
                "grade":         grade,
                "sub_results": [
                    {
                        "sub_question_id":   sub.get("question_id", "q?") + "_s1",
                        "sub_question_text": q_text,
                        "intent":            intent,
                        "student_answer":    student_ans,
                        "model_answer":      model_ans,
                        "model_answer_source": "instructor-provided" if model_ans else "unavailable",
                        "model_answer_model": None,
                        "final_score":       final_score,
                        "grade":             grade,
                        "diversity_modifier": 1.0,
                        "components":        components,
                        "weights_used":      weights_used,
                        "component_labels":  {},
                        "feedback":          feedback,
                    }
                ],
            }
            new_submissions.append(migrated_sub)

        await db.history.update_one(
            {"_id": doc["_id"]},
            {"$set": {"submissions": new_submissions, "schema_version": 4}},
        )
        migrated += 1

    print(f"Done. {migrated} document(s) migrated to schema v4.")
    client.close()


if __name__ == "__main__":
    asyncio.run(migrate())
