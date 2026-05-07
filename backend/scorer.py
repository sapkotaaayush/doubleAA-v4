"""
Scoring module — v4.

Each question intent has its own weight profile. Parameters that are not
meaningful for an intent receive weight 0 and are suppressed from feedback.

Key design decisions:
  - recall and list have 0% reasoning — no false penalty for API method questions
  - readability is 0 for list/recall/define — choppy enumerated answers should not be
    penalized for short sentences
  - example usage is non-zero only for explain and analyze — these genuinely
    benefit from illustration
  - compare has higher question_fit weight because structural shape (contrast
    markers, two-sided treatment) is critical to the task
  - demonstrate has highest question_fit weight — step-by-step structure IS
    the answer form

Weights in each profile sum to 1.0 exactly.
"""

from __future__ import annotations

from typing import Dict, List, Tuple


# ─────────────────────────────────────────────────────────────────────────────
# Per-intent weight profiles
# ─────────────────────────────────────────────────────────────────────────────

INTENT_WEIGHTS: Dict[str, Dict[str, float]] = {
    "list": {
        "semantic":     0.20,
        "completeness": 0.28,
        "keyword":      0.20,
        "reasoning":    0.00,
        "question_fit": 0.14,
        "originality":  0.06,
        "consistency":  0.04,
        "grammar":      0.04,
        "redundancy":   0.04,
        "relevance":    0.00,
        "readability":  0.00,
        "example":      0.00,
    },
    "define": {
        "semantic":     0.20,
        "completeness": 0.16,
        "keyword":      0.14,
        "reasoning":    0.00,
        "question_fit": 0.12,
        "originality":  0.08,
        "consistency":  0.08,
        "grammar":      0.08,
        "redundancy":   0.08,
        "relevance":    0.06,
        "readability":  0.00,
        "example":      0.00,
    },
    "recall": {
        "semantic":     0.22,
        "completeness": 0.24,
        "keyword":      0.18,
        "reasoning":    0.00,
        "question_fit": 0.12,
        "originality":  0.06,
        "consistency":  0.06,
        "grammar":      0.04,
        "redundancy":   0.04,
        "relevance":    0.04,
        "readability":  0.00,
        "example":      0.00,
    },
    "explain": {
        "semantic":     0.16,
        "completeness": 0.14,
        "keyword":      0.08,
        "reasoning":    0.14,
        "question_fit": 0.08,
        "originality":  0.10,
        "consistency":  0.10,
        "grammar":      0.06,
        "redundancy":   0.06,
        "relevance":    0.06,
        "readability":  0.04,
        "example":      0.08,
    },
    "compare": {
        "semantic":     0.14,
        "completeness": 0.16,
        "keyword":      0.08,
        "reasoning":    0.10,
        "question_fit": 0.14,
        "originality":  0.10,
        "consistency":  0.10,
        "grammar":      0.06,
        "redundancy":   0.06,
        "relevance":    0.06,
        "readability":  0.04,
        "example":      0.00,
    },
    "analyze": {
        "semantic":     0.12,
        "completeness": 0.12,
        "keyword":      0.08,
        "reasoning":    0.18,
        "question_fit": 0.08,
        "originality":  0.10,
        "consistency":  0.14,
        "grammar":      0.06,
        "redundancy":   0.06,
        "relevance":    0.06,
        "readability":  0.04,
        "example":      0.06,
    },
    "demonstrate": {
        "semantic":     0.12,
        "completeness": 0.12,
        "keyword":      0.08,
        "reasoning":    0.10,
        "question_fit": 0.18,
        "originality":  0.08,
        "consistency":  0.08,
        "grammar":      0.08,
        "redundancy":   0.08,
        "relevance":    0.06,
        "readability":  0.04,
        "example":      0.00,
    },
}

# Fallback if intent is unrecognized
INTENT_WEIGHTS["default"] = INTENT_WEIGHTS["explain"]


COMPONENT_LABELS: Dict[str, str] = {
    "semantic":     "Semantic similarity",
    "completeness": "Completeness",
    "reasoning":    "Reasoning & depth",
    "originality":  "Originality",
    "consistency":  "Logical consistency",
    "keyword":      "Keyword coverage",
    "question_fit": "Question-type fit",
    "grammar":      "Grammar",
    "redundancy":   "Non-redundancy",
    "relevance":    "Relevance (on-topic)",
    "readability":  "Readability",
    "example":      "Example usage",
}


def get_weights(intent: str) -> Dict[str, float]:
    """Return the weight profile for the given intent."""
    return INTENT_WEIGHTS.get(intent, INTENT_WEIGHTS["default"])


def active_parameters(intent: str) -> List[str]:
    """Return parameters with non-zero weight for the given intent."""
    return [k for k, v in get_weights(intent).items() if v > 0]


def compute_final_score(
    components: Dict[str, float],
    intent: str,
) -> Dict:
    """
    Compute the final 0-100 score using the intent-specific weight profile.

    Only components present in the dict AND non-zero in the weight profile
    contribute. Their weights are renormalized to sum to 1.0 so the score
    stays on the 0-100 scale even if some engines return no data.
    """
    weights = get_weights(intent)
    active = {k: v for k, v in components.items() if k in weights and weights[k] > 0}
    if not active:
        return {
            "final_score": 0.0,
            "components": {},
            "weights_used": {},
            "active_intent": intent,
        }

    total_w = sum(weights[k] for k in active)
    renorm = {k: weights[k] / total_w for k in active}
    final = sum(active[k] * renorm[k] for k in active) * 100.0

    return {
        "final_score": round(final, 1),
        "components": {k: round(float(v) * 100.0, 1) for k, v in active.items()},
        "weights_used": {k: round(w * 100.0, 1) for k, w in renorm.items()},
        "active_intent": intent,
    }


def rank_impact(
    components: Dict[str, float],
    weights_used: Dict[str, float],
) -> List[Tuple[str, float]]:
    """Rank components by how much they dragged the final score down."""
    impacts: List[Tuple[str, float]] = []
    for key, score_pct in components.items():
        weight = weights_used.get(key, 0) / 100.0
        gap = max(0.0, 1.0 - (score_pct / 100.0))
        impacts.append((key, weight * gap))
    impacts.sort(key=lambda kv: kv[1], reverse=True)
    return impacts


def grade_letter(score: float) -> str:
    if score >= 90: return "A"
    if score >= 80: return "B"
    if score >= 70: return "C"
    if score >= 60: return "D"
    return "F"
