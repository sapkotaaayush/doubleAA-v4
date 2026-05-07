"""Evaluation engines. Each engine exposes `score(student, model, question) -> dict`."""

from .semantic_engine import SemanticEngine
from .keyword_engine import KeywordEngine
from .grammar_engine import GrammarEngine
from .contradiction_engine import ContradictionEngine
from .completeness_engine import CompletenessEngine
from .originality_engine import OriginalityEngine
from .reasoning_engine import ReasoningEngine
from .structure_engine import StructureEngine
from .readability_engine import ReadabilityEngine

__all__ = [
    "SemanticEngine",
    "KeywordEngine",
    "GrammarEngine",
    "ContradictionEngine",
    "CompletenessEngine",
    "OriginalityEngine",
    "ReasoningEngine",
    "StructureEngine",
    "ReadabilityEngine",
]
