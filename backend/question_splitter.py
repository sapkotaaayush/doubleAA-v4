"""
Question splitter module.

Detects whether a question contains multiple distinct tasks (different intents)
and splits it into sub-questions. Each sub-question gets an intent label used
by the per-intent weight system.

Detection strategy:
  1. Split the question text into sentences at sentence boundaries.
  2. Classify each sentence for intent using the same keyword cascade as the
     structure engine — but we maintain the full list here to avoid importing
     a heavy engine module into the extraction pipeline.
  3. If consecutive sentences have DIFFERENT intents → split point.
  4. Consecutive sentences with the SAME intent are merged into one sub-question.
  5. If all sentences share one intent → return a single sub-question (no split).

Intent priority order matters — more specific patterns before generic ones.

Example:
  Input:  "What is the role of EventListener? List the different listeners."
  Output: [
    {id: "q1_s1", text: "What is the role of EventListener?", intent: "define"},
    {id: "q1_s2", text: "List the different listeners.", intent: "list"}
  ]

  Input:  "Explain RMI architecture in detail."
  Output: [
    {id: "q1_s1", text: "Explain RMI architecture in detail.", intent: "recall"}
  ]
  → No split, single sub-question, single textarea in UI.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class SubQuestion:
    id: str
    text: str
    intent: str


# ─────────────────────────────────────────────────────────────────────────────
# Intent detection — same logic as structure_engine but standalone
# Priority order: recall > list > define > compare > demonstrate > analyze >
#                 explain (most generic, last resort)
# ─────────────────────────────────────────────────────────────────────────────

_INTENT_PATTERNS = [
    ("recall", [
        r"\bwhat are the (key |main |important |basic )?(methods|functions|interfaces|"
        r"steps|stages|phases|components|features|types|properties|attributes|"
        r"operations|commands|annotations|keywords)\b",
        r"\bstate (the |all )?(methods|steps|stages|types|features)\b",
        r"\bname (the |all )?(methods|steps|stages|types|features)\b",
        r"\bwhat (methods|functions|interfaces)\b",
    ]),
    ("list", [
        r"\blist\b",
        r"\benumerate\b",
        r"\bgive (the |a )?(list|names|examples)\b",
        r"\bwhat are the\b(?!.*\b(role|purpose|advantage|benefit|difference)\b)",
        r"\bidentify\b",
        r"\bmention\b",
    ]),
    ("define", [
        r"\bwhat is\b",
        r"\bwhat are\b(?!.*\bkey\b)",
        r"\bdefine\b",
        r"\bmeaning of\b",
    ]),
    ("compare", [
        r"\bcompare\b",
        r"\bcontrast\b",
        r"\bdifferentiate\b",
        r"\bdistinguish\b",
        r"\bdifference between\b",
        r"\bsimilarities\b",
        r"\bversus\b",
        r"\b vs \b",
    ]),
    ("demonstrate", [
        r"\bwrite (a |an )?(program|code|servlet|class|function|method)\b",
        r"\bshow (with |using )?example\b",
        r"\bcreate (a |an )?(program|class|servlet|application)\b",
        r"\bimplementation\b",
        r"\bprove\b",
    ]),
    ("analyze", [
        r"\bevaluate\b",
        r"\banalyze\b",
        r"\banalyse\b",
        r"\bcritique\b",
        r"\bjustify\b",
        r"\bwhy (is|are|does|do)\b",
        r"\badvantages? and disadvantages?\b",
    ]),
    ("explain", [
        # Most generic — catches everything not caught above
        r"\bexplain\b",
        r"\bdescribe\b",
        r"\bdiscuss\b",
        r"\belaborate\b",
        r"\bhow (does|do|is|are|can)\b",
        r"\bshort notes?\b",
        r"\bbriefly\b",
    ]),
]

_COMPILED: List[tuple[str, List[re.Pattern]]] = [
    (intent, [re.compile(p, re.IGNORECASE) for p in patterns])
    for intent, patterns in _INTENT_PATTERNS
]


def detect_intent(sentence: str) -> str:
    """Return the best-matching intent for a single sentence."""
    for intent, patterns in _COMPILED:
        if any(p.search(sentence) for p in patterns):
            return intent
    return "explain"  # safe default


# ─────────────────────────────────────────────────────────────────────────────
# Sentence splitting
# ─────────────────────────────────────────────────────────────────────────────

_SENT_SPLIT = re.compile(
    r"(?<=[.!?])\s+(?=[A-Z])|(?<=\.)\s+(?=[A-Z])|(?<=[?!])\s+"
)


def _split_sentences(text: str) -> List[str]:
    text = text.strip()
    if not text:
        return []
    parts = _SENT_SPLIT.split(text)
    # Filter out very short fragments that are likely artefacts
    return [p.strip() for p in parts if len(p.strip()) > 4]


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def split_question(question_id: str, question_text: str) -> List[SubQuestion]:
    """
    Split a question into one or more sub-questions with intent labels.

    If no split is needed (single intent throughout), returns a list with
    exactly one SubQuestion whose text is the full original question.
    """
    sentences = _split_sentences(question_text)

    if not sentences:
        return [SubQuestion(id=f"{question_id}_s1", text=question_text,
                            intent="explain")]

    if len(sentences) == 1:
        return [SubQuestion(id=f"{question_id}_s1", text=sentences[0],
                            intent=detect_intent(sentences[0]))]

    # Classify each sentence and group consecutive sentences with the same intent.
    classified = [(s, detect_intent(s)) for s in sentences]

    groups: List[tuple[str, str]] = []  # (merged_text, intent)
    current_sentences = [classified[0][0]]
    current_intent = classified[0][1]

    for text, intent in classified[1:]:
        if intent == current_intent:
            current_sentences.append(text)
        else:
            groups.append((" ".join(current_sentences), current_intent))
            current_sentences = [text]
            current_intent = intent

    groups.append((" ".join(current_sentences), current_intent))

    # If everything collapsed into one group → no split
    if len(groups) == 1:
        return [SubQuestion(id=f"{question_id}_s1", text=question_text,
                            intent=groups[0][1])]

    return [
        SubQuestion(
            id=f"{question_id}_s{idx + 1}",
            text=text,
            intent=intent,
        )
        for idx, (text, intent) in enumerate(groups)
    ]
