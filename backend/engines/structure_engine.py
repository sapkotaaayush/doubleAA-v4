"""
Structure and question-type alignment engine — v4.

Key change from v3: the `recall` intent has been added between `list` and
`define` in the priority cascade. It matches questions about fixed technical
fact sets (API methods, lifecycle stages, architecture components, protocol
steps) where the expected answer is a structured enumeration of established
facts — not a causal argument.

Intent priority order (first match wins):
  recall > list > compare > define > demonstrate > analyze > explain

`recall` is checked BEFORE `list` because patterns like "What are the key
methods of HttpSession?" would otherwise match the generic `list` cascade
("what are the") before hitting the recall patterns.
"""

from __future__ import annotations

import re
from typing import Dict, List


_QUESTION_INTENTS: Dict[str, List[str]] = {
    # recall: named technical artifacts, fixed fact sets — checked FIRST
    "recall": [
        "what are the methods",
        "what are the key methods",
        "what are the main methods",
        "key methods provided",
        "methods provided",
        "methods available",
        "what are the steps",
        "what are the phases",
        "what are the stages",
        "what are the components",
        "what are the layers",
        "what are the types of",
        "what are the features of",
        "what are the properties of",
        "what are the interfaces",
        "state the methods",
        "state the steps",
        "name the methods",
        "name the components",
        "life cycle",
        "lifecycle",
        "architecture",
    ],
    "list": [
        "list",
        "enumerate",
        "name ",
        "identify ",
        "mention",
        "give the",
        "state the",
        "what are the",
    ],
    "compare": [
        "compare",
        "contrast",
        "differentiate",
        "distinguish",
        "difference between",
        "similarities between",
        "versus",
        " vs ",
    ],
    "define": [
        "what is ",
        "what are ",
        "define",
        "meaning of",
    ],
    "demonstrate": [
        "write a program",
        "write a code",
        "write a servlet",
        "write a class",
        "write a function",
        "show with example",
        "show using example",
        "create a program",
        "create a servlet",
        "create an application",
        "implement",
        "derive",
        "prove",
    ],
    "analyze": [
        "analyze",
        "analyse",
        "evaluate",
        "examine",
        "critique",
        "assess",
        "justify",
        "advantages and disadvantages",
    ],
    "explain": [
        "explain",
        "describe",
        "discuss",
        "elaborate",
        "how does",
        "how do ",
        "why does",
        "why do ",
        "short notes",
        "brief",
    ],
}

_LIST_MARKERS = re.compile(
    r"(?:(?:^|\n)\s*(?:\d+[\.\)]|[-•*])\s)"
    r"|\b(?:first(?:ly)?|second(?:ly)?|third(?:ly)?|fourth(?:ly)?|"
    r"lastly|finally|moreover|furthermore|additionally|also)\b",
    re.IGNORECASE,
)

_CONTRAST_MARKERS = re.compile(
    r"\b(?:whereas|while|however|but|on the other hand|in contrast|"
    r"unlike|differ|different from|similar|similarly|both|neither|"
    r"on one hand|conversely)\b",
    re.IGNORECASE,
)


class StructureEngine:
    def score(self, student: str, model: str, question: str) -> Dict:
        student = student.strip()
        question_intent = _detect_intent(question)
        if not student:
            return {
                "fit_score": 0.0,
                "detected_intent": question_intent,
                "expected_shape": _expected_shape(question_intent),
                "observed_features": {},
            }
        fit_score, features = _score_fit(student, question_intent)
        return {
            "fit_score": float(fit_score),
            "detected_intent": question_intent,
            "expected_shape": _expected_shape(question_intent),
            "observed_features": features,
        }


def _detect_intent(question: str) -> str:
    q = question.lower()
    for intent, keywords in _QUESTION_INTENTS.items():
        if any(kw in q for kw in keywords):
            return intent
    return "explain"


def _expected_shape(intent: str) -> str:
    return {
        "recall":      "Structured factual summary covering all standard components/methods/stages",
        "list":        "Enumerated items (bullets, numbering, or 'first/second/...' structure)",
        "compare":     "Both subjects addressed with explicit contrast markers",
        "define":      "Concise definition; avoid tangents",
        "explain":     "Elaboration with reasoning markers (because, therefore, ...)",
        "analyze":     "Multiple perspectives with evaluative language",
        "demonstrate": "Step-by-step code or derivation",
    }.get(intent, "Elaborated response with reasoning")


def _score_fit(answer: str, intent: str) -> tuple[float, Dict]:
    words = len(answer.split())
    features: Dict = {"word_count": words}

    if intent in ("list", "recall"):
        items = len(_LIST_MARKERS.findall(answer))
        features["enumeration_markers"] = items
        if intent == "recall":
            # Recall answers can be prose + enumeration — be lenient
            score = min(1.0, 0.5 + (items / 6.0) * 0.5)
        else:
            score = min(1.0, items / 3.0)
        return score, features

    if intent == "compare":
        contrast = len(_CONTRAST_MARKERS.findall(answer))
        features["contrast_markers"] = contrast
        marker_score = min(1.0, contrast / 2.0)
        length_score = min(1.0, words / 60.0)
        return float(marker_score * 0.7 + length_score * 0.3), features

    if intent == "define":
        if words <= 80:
            score = 1.0
        else:
            score = max(0.3, 1.0 - (words - 80) / 100.0)
        features["is_concise"] = words <= 80
        return score, features

    if intent == "demonstrate":
        step_markers = len(_LIST_MARKERS.findall(answer))
        has_steps = step_markers >= 2 or bool(re.search(r"\bstep\s+\d+\b", answer, re.I))
        features["step_markers"] = step_markers
        length_score = min(1.0, words / 80.0)
        return float((0.6 if has_steps else 0.3) + length_score * 0.4), features

    if intent == "analyze":
        contrast = len(_CONTRAST_MARKERS.findall(answer))
        features["perspective_markers"] = contrast
        length_score = min(1.0, words / 80.0)
        return float(min(1.0, contrast / 2.0) * 0.5 + length_score * 0.5), features

    # explain (default)
    length_score = min(1.0, words / 60.0)
    features["length_ratio"] = length_score
    return float(length_score), features
