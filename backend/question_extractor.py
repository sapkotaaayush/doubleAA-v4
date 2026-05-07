"""
Question extraction module.

Heuristic-driven question boundary detection. The input is raw text from the
PDF parser; the output is a list of (question, optional_model_answer) pairs.

Detection strategy (applied in order, first match wins):

1. Numbered questions:    "1.", "1)", "Q1.", "Question 1:", "(a)", "a)"
2. Bulleted questions:    "-", "•", "*"
3. Interrogative lines:   paragraph ending with "?"

An optional model answer can follow each question, introduced by one of:
  "Answer:", "Ans:", "Model Answer:", "Expected Answer:"
If no such marker exists, model_answer is None and the analyzer will fall back
to any model answer supplied from the frontend.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional

# Markers that introduce a model/sample answer block inside the PDF itself.
_ANSWER_MARKERS = re.compile(
    r"^\s*(?:answer|ans|model\s+answer|expected\s+answer|solution)\s*[:\-\.]\s*",
    re.IGNORECASE,
)

# Patterns that mark the *start* of a question line.
_QUESTION_PATTERNS = [
    # Q1. / Q1) / Question 1:
    re.compile(r"^\s*(?:Q(?:uestion)?\s*)?(\d{1,3})\s*[\.\)\:]\s+(.+)", re.IGNORECASE),
    # (a) / a) / (i)
    re.compile(r"^\s*\(?([a-z]|[ivx]{1,4})\)\s+(.+)", re.IGNORECASE),
    # Bulleted: -, •, *
    re.compile(r"^\s*[\-\u2022\*]\s+(.+)"),
]


@dataclass
class ExtractedQuestion:
    id: str
    text: str
    model_answer: Optional[str] = None


def extract_questions(full_text: str) -> List[ExtractedQuestion]:
    """
    Walk the document line-by-line, grouping consecutive lines into question blocks.
    When a new question marker is detected, flush the current block.
    """
    lines = full_text.splitlines()
    blocks: List[List[str]] = []
    current: List[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            # Blank line: paragraph boundary, but don't flush — questions can span paragraphs.
            if current:
                current.append("")
            continue

        if _is_question_start(stripped) and current:
            blocks.append(current)
            current = [stripped]
        else:
            current.append(stripped)

    if current:
        blocks.append(current)

    # Drop any leading "preamble" blocks that are not actually questions.
    questions: List[ExtractedQuestion] = []
    for idx, block in enumerate(blocks, start=1):
        if not _block_is_question(block):
            continue
        question_text, model_answer = _split_question_and_answer(block)
        question_text = _clean_question(question_text)
        if not question_text:
            continue
        questions.append(
            ExtractedQuestion(
                id=f"q{len(questions) + 1}",
                text=question_text,
                model_answer=model_answer,
            )
        )

    # Fallback: if we found nothing, treat every paragraph ending in "?" as a question.
    if not questions:
        questions = _fallback_interrogative_split(full_text)

    return questions


# --------------------------------------------------------------------------- #
# Internal helpers                                                            #
# --------------------------------------------------------------------------- #

def _is_question_start(line: str) -> bool:
    return any(p.match(line) for p in _QUESTION_PATTERNS)


def _block_is_question(block: List[str]) -> bool:
    """A block counts as a question if its first non-empty line matches a question pattern."""
    for line in block:
        if line.strip():
            return _is_question_start(line.strip())
    return False


def _split_question_and_answer(block: List[str]) -> tuple[str, Optional[str]]:
    """
    Split a block at the first line matching an answer marker.
    Returns (question_text, model_answer_or_None).
    """
    question_lines: List[str] = []
    answer_lines: List[str] = []
    in_answer = False

    for line in block:
        if not in_answer and _ANSWER_MARKERS.match(line):
            # Strip the marker itself, keep the rest of the line as answer content.
            remainder = _ANSWER_MARKERS.sub("", line).strip()
            if remainder:
                answer_lines.append(remainder)
            in_answer = True
            continue
        if in_answer:
            answer_lines.append(line)
        else:
            question_lines.append(line)

    question_text = " ".join(l for l in question_lines if l).strip()
    model_answer = " ".join(l for l in answer_lines if l).strip() or None
    return question_text, model_answer


def _clean_question(text: str) -> str:
    """Strip leading enumerator (e.g., '1.', 'Q1:', '(a)') from a question."""
    for pattern in _QUESTION_PATTERNS:
        m = pattern.match(text)
        if m:
            # Return the captured body, not the enumerator.
            return m.group(m.lastindex).strip()
    return text.strip()


def _fallback_interrogative_split(full_text: str) -> List[ExtractedQuestion]:
    """Last-resort splitter: each "?" ends a question candidate."""
    # Split on paragraph boundaries first, then pick those that end with "?".
    paragraphs = re.split(r"\n\s*\n", full_text)
    candidates: List[ExtractedQuestion] = []
    for para in paragraphs:
        para = para.strip()
        if para.endswith("?") and len(para) > 10:
            candidates.append(
                ExtractedQuestion(
                    id=f"q{len(candidates) + 1}",
                    text=para,
                    model_answer=None,
                )
            )
    return candidates
