"""
Keyword evaluation engine.

Extracts content-bearing keywords (nouns, proper nouns, verbs, adjectives)
from the model answer using spaCy, then checks which of those appear in the
student's answer. Also flags under-use (missing critical terms) and over-use
(the same keyword hammered well beyond its natural frequency in the model).

Separately, detects "example markers" — phrases like "for example", "e.g.",
"such as" — as a proxy for whether the student illustrated their point.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Set

import spacy


_CONTENT_POS = {"NOUN", "PROPN", "VERB", "ADJ"}
_EXAMPLE_MARKERS = re.compile(
    r"\b(for\s+example|for\s+instance|e\.g\.|such\s+as|like\s+when|to\s+illustrate)\b",
    re.IGNORECASE,
)
_OVERUSE_MULTIPLIER = 3.0  # student uses a term >3x more than model → overuse


class KeywordEngine:
    def __init__(self) -> None:
        self._nlp = spacy.load("en_core_web_sm", disable=["ner", "parser"])

    def score(self, student: str, model: str, question: str) -> Dict:
        if not student.strip():
            return _empty_result()

        model_keywords = self._extract_keywords(model) if model.strip() else self._extract_keywords(question)
        if not model_keywords:
            return _empty_result()

        student_counts = self._lemma_counts(student)
        model_counts = self._lemma_counts(model if model.strip() else question)

        covered: Set[str] = set()
        missing: Set[str] = set()
        overused: Set[str] = set()

        for kw in model_keywords:
            student_freq = student_counts.get(kw, 0)
            model_freq = model_counts.get(kw, 0)

            if student_freq == 0:
                missing.add(kw)
                continue

            covered.add(kw)

            # Over-use detection is only meaningful when we have a model reference count.
            if model_freq > 0 and student_freq > max(2, model_freq * _OVERUSE_MULTIPLIER):
                overused.add(kw)

        coverage = len(covered) / len(model_keywords) if model_keywords else 0.0

        # Example usage — binary-ish signal with a small bonus for multiple examples.
        example_hits = len(_EXAMPLE_MARKERS.findall(student))
        example_score = min(1.0, example_hits / 2.0)

        return {
            "coverage": coverage,
            "covered": sorted(covered),
            "missing": sorted(missing),
            "overused": sorted(overused),
            "example_score": example_score,
            "example_count": example_hits,
        }

    # ------------------------------------------------------------------ #
    # Internal                                                           #
    # ------------------------------------------------------------------ #

    def _extract_keywords(self, text: str) -> Set[str]:
        doc = self._nlp(text)
        return {
            tok.lemma_.lower()
            for tok in doc
            if tok.pos_ in _CONTENT_POS
            and not tok.is_stop
            and tok.is_alpha
            and len(tok.lemma_) > 2
        }

    def _lemma_counts(self, text: str) -> Counter:
        doc = self._nlp(text)
        return Counter(
            tok.lemma_.lower()
            for tok in doc
            if tok.is_alpha and not tok.is_stop and len(tok.lemma_) > 2
        )


def _empty_result() -> Dict:
    return {
        "coverage": 0.0,
        "covered": [],
        "missing": [],
        "overused": [],
        "example_score": 0.0,
        "example_count": 0,
    }
