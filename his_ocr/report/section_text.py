"""Plain-text layout for examination reports and medical records."""

from __future__ import annotations

from collections.abc import Sequence

from ..ocr.types import OcrLine
from .layout import reading_order

_HEADING_BOUNDARIES = frozenset(" \t\u3000:：。．.\n")


def _is_heading_line(text: str, headings: Sequence[str]) -> bool:
    stripped = text.strip()
    for heading in sorted(headings, key=len, reverse=True):
        if not stripped.startswith(heading):
            continue
        remainder = stripped[len(heading) :]
        if not remainder or remainder[0] in _HEADING_BOUNDARIES:
            return True
    return False


def format_sectioned(
    lines: Sequence[OcrLine],
    headings: Sequence[str],
) -> tuple[str, bool]:
    """Keep every line and add a blank line before each existing section heading.

    The returned boolean says whether at least one heading was recognized.
    """
    output: list[str] = []
    found_heading = False

    for line in reading_order(lines):
        text = line.text.strip()
        if not text:
            continue
        if _is_heading_line(text, headings):
            found_heading = True
            if output:
                output.append("")
        output.append(text)

    return "\n".join(output), found_heading
