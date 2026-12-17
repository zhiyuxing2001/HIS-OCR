"""General-purpose plain-text layout."""

from __future__ import annotations

from collections.abc import Sequence

from ..ocr.types import OcrLine
from .normalize import format_visual_rows


def format_generic(lines: Sequence[OcrLine]) -> str:
    """Return all OCR text in visual-row reading order without adding labels."""
    return format_visual_rows(lines)
