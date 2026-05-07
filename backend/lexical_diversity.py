"""
Lexical diversity module.

Computes Type-Token Ratio (TTR = unique_words / total_words) over a student's
answer and returns a score modifier in [0, 1] that suppresses the final score
when the answer consists largely of repeated keywords.

This is NOT a quality parameter — it is an integrity check. It catches answers
like "adapter classes adapter classes adapter classes..." which would otherwise
score highly on semantic similarity and keyword coverage despite containing no
real content.

Modifier formula:
  - If total_word_count < MIN_WORDS: modifier = 1.0  (too short to measure fairly)
  - If TTR >= DIVERSITY_THRESHOLD: modifier = 1.0    (healthy diversity)
  - Otherwise: modifier = TTR / DIVERSITY_THRESHOLD  (linear decay to 0)

Constants are intentionally conservative:
  - MIN_WORDS = 15: answers shorter than this are naturally low-TTR and should
    not be penalized just for brevity.
  - DIVERSITY_THRESHOLD = 0.35: technical answers legitimately repeat domain
    terms (e.g. "EventListener", "ActionListener"...) so the floor is lower than
    general prose. Anything below 0.35 is very hard to achieve accidentally.
"""

from __future__ import annotations

import re
from typing import Dict

MIN_WORDS = 15
DIVERSITY_THRESHOLD = 0.35

_WORD_RE = re.compile(r"\b[a-zA-Z][a-zA-Z0-9\-']*\b")


def compute_ttr(text: str) -> float:
    """Return the Type-Token Ratio for a string. 0.0 if empty."""
    tokens = [t.lower() for t in _WORD_RE.findall(text or "")]
    if not tokens:
        return 0.0
    return len(set(tokens)) / len(tokens)


def diversity_modifier(text: str) -> Dict:
    """
    Return modifier info dict:
      {
        "modifier": float in [0, 1],
        "ttr": float,
        "word_count": int,
        "penalized": bool,
        "suppression_pct": float  # e.g. 43.5 means score reduced by 43.5%
      }
    """
    tokens = [t.lower() for t in _WORD_RE.findall(text or "")]
    word_count = len(tokens)

    if word_count < MIN_WORDS:
        return {
            "modifier": 1.0,
            "ttr": compute_ttr(text),
            "word_count": word_count,
            "penalized": False,
            "suppression_pct": 0.0,
        }

    ttr = len(set(tokens)) / word_count

    if ttr >= DIVERSITY_THRESHOLD:
        modifier = 1.0
        penalized = False
    else:
        modifier = round(ttr / DIVERSITY_THRESHOLD, 4)
        penalized = True

    return {
        "modifier": modifier,
        "ttr": round(ttr, 4),
        "word_count": word_count,
        "penalized": penalized,
        "suppression_pct": round((1.0 - modifier) * 100, 1),
    }
