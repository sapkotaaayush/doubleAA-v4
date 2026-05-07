"""
PDF parser module.

Extracts raw text and basic layout hints from a PDF. Kept deliberately small —
downstream logic lives in question_extractor.py so that this module can be
swapped for a different PDF backend (PyMuPDF, pypdf) without ripple effects.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import List

import pdfplumber


@dataclass
class ParsedPage:
    page_number: int
    text: str


@dataclass
class ParsedPDF:
    pages: List[ParsedPage]

    @property
    def full_text(self) -> str:
        return "\n\n".join(p.text for p in self.pages if p.text)


def parse_pdf(file_bytes: bytes) -> ParsedPDF:
    """Extract text from every page. Preserves layout where it helps downstream parsing."""
    pages: List[ParsedPage] = []
    with pdfplumber.open(BytesIO(file_bytes)) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            # layout=True preserves rough column structure — helpful for two-column papers.
            # x_tolerance keeps words from being glued together across wide spaces.
            text = page.extract_text(layout=False, x_tolerance=1.5) or ""
            # Normalize whitespace but preserve paragraph breaks.
            text = _normalize(text)
            pages.append(ParsedPage(page_number=idx, text=text))
    return ParsedPDF(pages=pages)


def _normalize(text: str) -> str:
    """Collapse runs of spaces/tabs but keep newlines for paragraph detection."""
    lines = [line.rstrip() for line in text.splitlines()]
    # Drop trailing empty lines but preserve intentional blank lines between paragraphs.
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)
