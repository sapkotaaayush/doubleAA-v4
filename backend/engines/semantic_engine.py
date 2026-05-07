"""
Semantic similarity engine.

Uses SBERT (sentence-transformers/all-MiniLM-L6-v2) to produce dense
embeddings, then compares via cosine similarity. In addition to the overall
student-vs-model similarity, it computes a per-sentence relevance profile for
the student's answer — any student sentence with low similarity to both the
question and the model answer is flagged as filler/off-topic.
"""

from __future__ import annotations

import re
from typing import Dict, List

import numpy as np
from sentence_transformers import SentenceTransformer


_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_RELEVANCE_THRESHOLD = 0.30  # cosine below this => likely off-topic/filler


class SemanticEngine:
    def __init__(self) -> None:
        self._model = SentenceTransformer(_MODEL_NAME)

    # ------------------------------------------------------------------ #
    # Public                                                             #
    # ------------------------------------------------------------------ #

    def score(self, student: str, model: str, question: str) -> Dict[str, float]:
        if not student.strip():
            return {"similarity": 0.0, "relevance": 0.0, "offtopic_sentences": []}

        if not model.strip():
            # No reference answer: fall back to question-only relevance.
            sim = self._cosine(student, question)
            relevance, offtopic = self._relevance_profile(student, question, None)
            return {
                "similarity": float(sim),
                "relevance": relevance,
                "offtopic_sentences": offtopic,
            }

        similarity = self._cosine(student, model)
        relevance, offtopic = self._relevance_profile(student, question, model)
        return {
            "similarity": float(similarity),
            "relevance": relevance,
            "offtopic_sentences": offtopic,
        }

    def embed(self, texts: List[str]) -> np.ndarray:
        """Expose embedding for reuse by other engines (e.g., CompletenessEngine)."""
        return self._model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)

    # ------------------------------------------------------------------ #
    # Internal                                                           #
    # ------------------------------------------------------------------ #

    def _cosine(self, a: str, b: str) -> float:
        emb = self._model.encode([a, b], convert_to_numpy=True, normalize_embeddings=True)
        # Embeddings are already unit-normalized, so dot product == cosine similarity.
        sim = float(np.dot(emb[0], emb[1]))
        # Clamp to [0, 1] for scoring stability (cosine of near-orthogonal is ~0).
        return max(0.0, min(1.0, sim))

    def _relevance_profile(
        self,
        student: str,
        question: str,
        model: str | None,
    ) -> tuple[float, List[str]]:
        """
        For each sentence in the student's answer, compute max similarity to
        (question, model). Sentences below threshold are flagged as filler.
        Returns (relevance_score, list_of_offtopic_sentences).
        """
        sentences = _split_sentences(student)
        if not sentences:
            return 0.0, []

        anchors = [question] + ([model] if model else [])
        anchor_emb = self._model.encode(anchors, convert_to_numpy=True, normalize_embeddings=True)
        sent_emb = self._model.encode(sentences, convert_to_numpy=True, normalize_embeddings=True)

        # sims[i, j] = cosine(sentence_i, anchor_j)
        sims = sent_emb @ anchor_emb.T
        max_per_sentence = sims.max(axis=1)

        offtopic = [
            sentences[i]
            for i, s in enumerate(max_per_sentence)
            if s < _RELEVANCE_THRESHOLD
        ]
        relevance = 1.0 - (len(offtopic) / len(sentences))
        return float(relevance), offtopic


# ---------------------------------------------------------------------- #
# Utilities                                                              #
# ---------------------------------------------------------------------- #

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def _split_sentences(text: str) -> List[str]:
    # Lightweight splitter — avoids a spaCy dependency here since we only need rough splits.
    text = text.strip()
    if not text:
        return []
    parts = _SENT_SPLIT.split(text)
    return [p.strip() for p in parts if p.strip()]
