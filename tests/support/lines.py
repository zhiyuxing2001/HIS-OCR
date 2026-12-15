"""Factory helpers for deterministic OCR line fixtures."""

from __future__ import annotations

from collections.abc import Sequence

from his_ocr.ocr.types import OcrLine, OcrPage


def make_line(
    text: str,
    left: float,
    top: float,
    *,
    width: float = 80.0,
    height: float = 30.0,
    confidence: float = 0.99,
) -> OcrLine:
    right = left + width
    bottom = top + height
    return OcrLine(
        text=text,
        confidence=confidence,
        points=(
            (left, top),
            (right, top),
            (right, bottom),
            (left, bottom),
        ),
    )


def make_page(
    lines: Sequence[OcrLine],
    *,
    width: int = 1000,
    height: int = 600,
) -> OcrPage:
    return OcrPage(width=width, height=height, lines=tuple(lines))
