"""
Completeness and depth engine.

Splits the model answer into "key points" (sentences) and checks whether each
key point is covered somewhere in the student's answer via semantic
similarity. A key point is covered when at least one student sentence has
cosine similarity above a threshold with it.

Also computes a depth-of-explanation score: a ratio of the student's answer
length to the model answer's length, capped at 1.0. Very short answers get
penalized here even if they happen to capture the main topic.
"""

from __future__ import annotations

import re
from typing import Dict, List

import numpy as np

from .semantic_engine import SemanticEngine


_COVERAGE_THRESHOLD = 0.55
_DEPTH_FLOOR_RATIO = 0.6  # student answers >= 60% of model length get full depth score


class CompletenessEngine:
    def __init__(self, semantic_engine: SemanticEngine) -> None:
        # Reuse the SBERT model already loaded for the semantic engine —
        # avoids loading it twice.
        self._semantic = semantic_engine

    def score(self, student: str, model: str, question: str) -> Dict:
        if not model.strip():
            # No reference answer => fall back to depth-only completeness relative to question length.
            depth = self._depth_ratio(student, question)
            return {
                "completeness": depth,
                "covered_points": [],
                "missing_points": [],
                "depth": depth,
            }

        if not student.strip():
            key_points = _split_sentences(model)
            return {
                "completeness": 0.0,
                "covered_points": [],
                "missing_points": key_points,
                "depth": 0.0,
            }

        key_points = _split_sentences(model)
        student_sentences = _split_sentences(student)

        if not key_points or not student_sentences:
            depth = self._depth_ratio(student, model)
            return {
                "completeness": 0.0,
                "covered_points": [],
                "missing_points": key_points,
                "depth": depth,
            }

        kp_emb = self._semantic.embed(key_points)
        st_emb = self._semantic.embed(student_sentences)

        # For each key point, take max similarity across student sentences.
        sim_matrix = kp_emb @ st_emb.T  # shape: (num_kp, num_sent)
        best_per_kp = sim_matrix.max(axis=1)

        covered: List[str] = []
        missing: List[str] = []
        for kp, best in zip(key_points, best_per_kp):
            if float(best) >= _COVERAGE_THRESHOLD:
                covered.append(kp)
            else:
                missing.append(kp)

        completeness = len(covered) / len(key_points)
        depth = self._depth_ratio(student, model)

        return {
            "completeness": float(completeness),
            "covered_points": covered,
            "missing_points": missing,
            "depth": depth,
        }

    def _depth_ratio(self, student: str, reference: str) -> float:
        s_words = len(student.split())
        r_words = len(reference.split())
        if r_words == 0:
            return 0.0 if s_words == 0 else 1.0
        # Student needs to reach DEPTH_FLOOR_RATIO * reference length for full score.
        target = max(1, int(r_words * _DEPTH_FLOOR_RATIO))
        return float(min(1.0, s_words / target))


# ---------------------------------------------------------------------- #
# Utilities                                                              #
# ---------------------------------------------------------------------- #

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def _split_sentences(text: str) -> List[str]:
    text = text.strip()
    if not text:
        return []
    parts = _SENT_SPLIT.split(text)
    return [p.strip() for p in parts if len(p.strip()) > 3]
