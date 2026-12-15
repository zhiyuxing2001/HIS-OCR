"""General-purpose plain-text layout."""

from __future__ import annotations

from collections.abc import Sequence

from ..ocr.types import OcrLine
from .layout import reading_order


def format_generic(lines: Sequence[OcrLine]) -> str:
    """Return all OCR text in reading order without adding labels."""
    return "\n".join(
        line.text.strip() for line in reading_order(lines) if line.text.strip()
    )
