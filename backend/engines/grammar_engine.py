"""
Grammar and language quality engine.

Uses `language_tool_python` which wraps LanguageTool — a rule-based grammar
checker with thousands of rules, covering grammar, spelling, punctuation, and
style. Score is based on error density (errors per 100 words) rather than a
raw count, so long answers aren't unfairly penalized.

A score of 1.0 = zero issues. Score decays linearly toward 0.0 at 10 errors
per 100 words — an answer that bad has much bigger problems than grammar.
"""

from __future__ import annotations

from typing import Dict, List

import language_tool_python


_DECAY_DENSITY = 10.0  # errors per 100 words at which grammar score == 0


class GrammarEngine:
    def __init__(self) -> None:
        # 'en-US' is the default; a self-hosted or remote LanguageTool server
        # can be used via `language_tool_python.LanguageTool('en-US', remote_server=...)`.
        self._tool = language_tool_python.LanguageTool("en-US")

    def score(self, student: str, model: str, question: str) -> Dict:
        text = student.strip()
        if not text:
            return {"score": 0.0, "issue_count": 0, "issues": [], "word_count": 0}

        word_count = len(text.split())
        matches = self._tool.check(text)

        # Filter out style-only suggestions to focus on actual grammar/spelling.
        filtered = [m for m in matches if m.ruleIssueType in {"grammar", "misspelling", "typographical"}]

        density = (len(filtered) / max(1, word_count)) * 100.0  # per 100 words
        raw = 1.0 - (density / _DECAY_DENSITY)
        grammar_score = max(0.0, min(1.0, raw))

        issues: List[Dict] = [
            {
                "message": m.message,
                "offset": m.offset,
                "length": m.errorLength,
                "suggestion": m.replacements[0] if m.replacements else None,
                "context": text[m.offset : m.offset + m.errorLength],
                "rule": m.ruleId,
            }
            # Cap the number of issues returned to avoid bloating the response.
            for m in filtered[:30]
        ]

        return {
            "score": grammar_score,
            "issue_count": len(filtered),
            "issues": issues,
            "word_count": word_count,
        }

    def close(self) -> None:
        """Release the underlying Java process. Call at application shutdown."""
        self._tool.close()
