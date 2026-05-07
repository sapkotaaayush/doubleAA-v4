"""
Reasoning and explanation-depth engine.

Replaces the old length-ratio "depth" with a more meaningful signal:
the density of *reasoning markers* in the student's answer, combined with
a length adequacy check to prevent gaming (a 10-word answer stuffed with
"because therefore hence" should not score maximum depth).

Reasoning markers are phrases that signal cause, consequence, or
justification — the linguistic surface of actually explaining *why* rather
than just stating *what*. Cheap to detect with regex, high-signal.
"""

from __future__ import annotations

import re
from typing import Dict, List


# Phrases that indicate the student is *explaining*, not just stating.
_REASONING_MARKERS: List[str] = [
    r"\bbecause\b", r"\bbecause of\b", r"\btherefore\b", r"\bthus\b",
    r"\bhence\b", r"\bsince\b", r"\bconsequently\b", r"\bas a result\b",
    r"\bfor this reason\b", r"\bthis is why\b", r"\bin order to\b",
    r"\bso that\b", r"\bdue to\b", r"\bowing to\b", r"\bthanks to\b",
    r"\bimplies that\b", r"\bmeans that\b", r"\bwhich means\b",
    r"\bleads to\b", r"\bleading to\b", r"\bresults in\b", r"\bresulting in\b",
    r"\bcauses\b", r"\bcaused by\b", r"\bgives rise to\b", r"\benables\b",
    r"\bprevents\b", r"\btriggers\b", r"\bfollows from\b",
]

# Elaboration markers — broader signal that the answer is fleshed out.
_ELABORATION_MARKERS: List[str] = [
    r"\bfor example\b", r"\bfor instance\b", r"\bspecifically\b",
    r"\bin particular\b", r"\bmore precisely\b", r"\bnamely\b",
    r"\bthat is\b", r"\bi\.e\.\b", r"\be\.g\.\b",
    r"\bin other words\b", r"\bto illustrate\b",
]


class ReasoningEngine:
    def score(self, student: str, model: str, question: str) -> Dict:
        student = student.strip()
        if not student:
            return {
                "reasoning_score": 0.0,
                "reasoning_marker_count": 0,
                "elaboration_marker_count": 0,
                "density_per_100_words": 0.0,
                "word_count": 0,
                "length_adequacy": 0.0,
                "depth_markers_found": [],
            }

        word_count = len(student.split())
        reasoning_count, reasoning_matches = _count_markers(student, _REASONING_MARKERS)
        elaboration_count, elaboration_matches = _count_markers(student, _ELABORATION_MARKERS)

        total_markers = reasoning_count + elaboration_count * 0.5  # elaboration counts half

        # Density-based marker score: 4+ markers per 100 words = strong reasoning.
        density = (total_markers / max(1, word_count)) * 100.0
        marker_score = min(1.0, density / 4.0)

        # Length adequacy: penalize answers shorter than 50 words regardless of marker density.
        if model.strip():
            expected_min = max(30, int(len(model.split()) * 0.5))
        else:
            expected_min = 50
        length_adequacy = min(1.0, word_count / expected_min)

        # Combine: the score can't exceed the length-adequacy ceiling.
        # A heavily marker-laden but very short answer is capped by length.
        reasoning_score = marker_score * (0.3 + 0.7 * length_adequacy)

        return {
            "reasoning_score": float(reasoning_score),
            "reasoning_marker_count": reasoning_count,
            "elaboration_marker_count": elaboration_count,
            "density_per_100_words": round(density, 2),
            "word_count": word_count,
            "length_adequacy": float(length_adequacy),
            "depth_markers_found": sorted(set(reasoning_matches + elaboration_matches))[:10],
        }


def _count_markers(text: str, markers: List[str]) -> tuple[int, List[str]]:
    text_lower = text.lower()
    total = 0
    found: List[str] = []
    for pattern in markers:
        matches = re.findall(pattern, text_lower)
        if matches:
            total += len(matches)
            # Record the matched token, stripping regex boundary chars for display.
            clean = pattern.replace(r"\b", "").replace("\\", "")
            found.append(clean)
    return total, found
