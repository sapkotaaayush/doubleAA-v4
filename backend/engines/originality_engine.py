"""
Originality and redundancy engine.

Two signals bundled because they both measure "information density per token":

1. **Paraphrase quality** — detects verbatim copying of the model answer via
   n-gram overlap. A student who paraphrases in their own words earns full
   credit; one who pastes chunks of the model answer earns none. This closes
   a major gap: without this engine, the semantic similarity score is 1.0 for
   a copy-paste answer.

2. **Redundancy** — detects when the student repeats themselves. Computed as
   pairwise cosine similarity between their own sentences. If sentence B is
   ~semantically equivalent to sentence A already in the answer, it's padding.

Both signals use only n-gram comparison (for paraphrase) and cosine similarity
on SBERT embeddings (for redundancy) — no RAG, no classifiers.
"""

from __future__ import annotations

import re
from typing import Dict, List

import numpy as np

from .semantic_engine import SemanticEngine


_NGRAM_SIZE = 4              # 4-grams catch verbatim lifting without flagging single technical terms
_REDUNDANCY_THRESHOLD = 0.80 # cosine above this => sentences are semantically equivalent
_MAX_SENTENCES = 20          # cap pairwise comparisons


class OriginalityEngine:
    def __init__(self, semantic_engine: SemanticEngine) -> None:
        self._semantic = semantic_engine

    def score(self, student: str, model: str, question: str) -> Dict:
        student = student.strip()
        if not student:
            return _empty_result()

        # --- Paraphrase quality --------------------------------------- #
        if model.strip():
            verbatim_fraction = _verbatim_overlap(student, model, n=_NGRAM_SIZE)
        else:
            verbatim_fraction = 0.0  # can't copy from a model answer that doesn't exist

        # Score decays linearly: 0% overlap → 1.0, 50%+ overlap → 0.0.
        # Below 5% is "natural technical overlap" and gets full credit.
        if verbatim_fraction < 0.05:
            paraphrase_score = 1.0
        else:
            paraphrase_score = max(0.0, 1.0 - (verbatim_fraction - 0.05) * 2.2)

        # --- Redundancy ----------------------------------------------- #
        sentences = _split_sentences(student)[:_MAX_SENTENCES]
        redundancy_ratio, redundant_pairs = self._compute_redundancy(sentences)
        redundancy_score = 1.0 - redundancy_ratio

        return {
            "originality": float(paraphrase_score),
            "redundancy_score": float(redundancy_score),
            "verbatim_fraction": float(verbatim_fraction),
            "redundant_pairs": redundant_pairs[:3],  # surface a few examples for feedback
            "sentence_count": len(sentences),
        }

    def _compute_redundancy(self, sentences: List[str]) -> tuple[float, List[Dict]]:
        if len(sentences) < 2:
            return 0.0, []

        embeddings = self._semantic.embed(sentences)
        sim_matrix = embeddings @ embeddings.T
        # Mask self-similarity on the diagonal.
        np.fill_diagonal(sim_matrix, 0.0)

        pairs: List[Dict] = []
        redundant_flags = np.zeros(len(sentences), dtype=bool)
        for i in range(len(sentences)):
            for j in range(i + 1, len(sentences)):
                if sim_matrix[i, j] >= _REDUNDANCY_THRESHOLD:
                    redundant_flags[j] = True  # later sentence counts as redundant
                    pairs.append({
                        "sentence_a": sentences[i],
                        "sentence_b": sentences[j],
                        "similarity": float(sim_matrix[i, j]),
                    })

        # Fraction of sentences that are redundant against an earlier one.
        redundancy_ratio = float(redundant_flags.sum()) / len(sentences)
        return redundancy_ratio, pairs


# ---------------------------------------------------------------------- #
# Utilities                                                              #
# ---------------------------------------------------------------------- #

_TOKEN_RE = re.compile(r"\b[a-zA-Z][a-zA-Z\-']+\b")
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def _tokens(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


def _ngrams(tokens: List[str], n: int) -> set:
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def _verbatim_overlap(student: str, model: str, n: int) -> float:
    """Fraction of the student's n-grams that also appear verbatim in the model answer."""
    student_tokens = _tokens(student)
    model_tokens = _tokens(model)
    student_ngrams = _ngrams(student_tokens, n)
    model_ngrams = _ngrams(model_tokens, n)
    if not student_ngrams:
        return 0.0
    overlap = student_ngrams & model_ngrams
    return len(overlap) / len(student_ngrams)


def _split_sentences(text: str) -> List[str]:
    text = text.strip()
    if not text:
        return []
    return [p.strip() for p in _SENT_SPLIT.split(text) if len(p.strip()) > 3]


def _empty_result() -> Dict:
    return {
        "originality": 0.0,
        "redundancy_score": 0.0,
        "verbatim_fraction": 0.0,
        "redundant_pairs": [],
        "sentence_count": 0,
    }
