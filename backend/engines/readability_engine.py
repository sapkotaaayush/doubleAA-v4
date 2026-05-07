"""
Readability engine.

Computes Flesch Reading Ease (a well-established deterministic formula)
and scores the answer against an *academic target band* of 30–65. This
range corresponds to "fairly difficult" to "difficult" prose — appropriate
for undergraduate academic writing.

- Above 80: too simplistic for academic work.
- Below 20: excessively dense, likely unreadable.
- 30–65: target band, full score.

Syllable counting uses a conservative vowel-group heuristic. It's not
perfect for every word but correlates well enough with true syllable counts
to make Flesch scores stable across answers.
"""

from __future__ import annotations

import re
from typing import Dict, List


_VOWELS = "aeiouy"
_WORD_RE = re.compile(r"\b[a-zA-Z][a-zA-Z\-']+\b")
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|(?<=[.!?])$")


# Target band for academic writing. Full score inside this band; linear decay outside.
_TARGET_LOW = 30.0
_TARGET_HIGH = 65.0


class ReadabilityEngine:
    def score(self, student: str, model: str, question: str) -> Dict:
        student = student.strip()
        if not student:
            return _empty()

        words = _WORD_RE.findall(student)
        sentences = [s for s in _SENT_SPLIT.split(student) if s.strip()]

        if not words or not sentences:
            return _empty()

        syllable_count = sum(_count_syllables(w) for w in words)
        word_count = len(words)
        sentence_count = max(1, len(sentences))

        avg_sentence_len = word_count / sentence_count
        avg_syllables_per_word = syllable_count / word_count

        # Standard Flesch Reading Ease formula.
        flesch = 206.835 - 1.015 * avg_sentence_len - 84.6 * avg_syllables_per_word

        score = _band_score(flesch)
        assessment = _assess(flesch)

        return {
            "readability_score": float(score),
            "flesch_score": round(flesch, 1),
            "avg_sentence_length": round(avg_sentence_len, 2),
            "avg_syllables_per_word": round(avg_syllables_per_word, 2),
            "assessment": assessment,
        }


# ---------------------------------------------------------------------- #
# Internal                                                               #
# ---------------------------------------------------------------------- #

def _count_syllables(word: str) -> int:
    """Conservative vowel-group syllable heuristic."""
    word = word.lower().strip("-'")
    if not word:
        return 1

    count = 0
    prev_vowel = False
    for ch in word:
        is_vowel = ch in _VOWELS
        if is_vowel and not prev_vowel:
            count += 1
        prev_vowel = is_vowel

    # Silent 'e' at the end (e.g. "make" → 1, not 2). Don't apply to "the".
    if word.endswith("e") and count > 1 and not word.endswith("le"):
        count -= 1

    return max(1, count)


def _band_score(flesch: float) -> float:
    """Full score inside the academic target band; linear decay outside."""
    if _TARGET_LOW <= flesch <= _TARGET_HIGH:
        return 1.0
    if flesch < _TARGET_LOW:
        # Too dense. Decay to 0 at flesch == 0.
        return max(0.0, flesch / _TARGET_LOW)
    # Too simple. Decay to 0 at flesch == 100.
    overshoot = flesch - _TARGET_HIGH
    return max(0.0, 1.0 - overshoot / (100 - _TARGET_HIGH))


def _assess(flesch: float) -> str:
    if flesch >= 80:
        return "Very easy — likely too simplistic for academic context."
    if flesch >= 65:
        return "Easy / plain English — on the accessible side of academic writing."
    if flesch >= 50:
        return "Fairly difficult — well-matched to academic writing."
    if flesch >= 30:
        return "Difficult — appropriate for technical/academic content."
    if flesch >= 10:
        return "Very difficult — prose may be overly dense."
    return "Extremely dense — consider breaking sentences up."


def _empty() -> Dict:
    return {
        "readability_score": 0.0,
        "flesch_score": 0.0,
        "avg_sentence_length": 0.0,
        "avg_syllables_per_word": 0.0,
        "assessment": "No content to analyze.",
    }
