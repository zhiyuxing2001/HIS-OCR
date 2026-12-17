"""Plain-text layout for examination reports and medical records."""

from __future__ import annotations

import re
from collections.abc import Sequence

from ..ocr.types import OcrLine
from .layout import group_rows
from .normalize import join_row_text

_HEADING_BOUNDARIES = frozenset(" \t\u3000:：。．.\n")
_INLINE_HEADING_RE = re.compile(r"\s*[:：]\s*")


def _is_heading_line(text: str, headings: Sequence[str]) -> bool:
    stripped = text.strip()
    for heading in sorted(headings, key=len, reverse=True):
        if not stripped.startswith(heading):
            continue
        remainder = stripped[len(heading) :]
        if not remainder or remainder[0] in _HEADING_BOUNDARIES:
            return True
    return False


def _split_inline_heading(
    text: str,
    headings: Sequence[str],
) -> tuple[str, str] | None:
    """Split ``标题：正文`` into a heading line and its printed content."""
    for heading in sorted(headings, key=len, reverse=True):
        if not text.startswith(heading):
            continue
        remainder = text[len(heading) :]
        match = _INLINE_HEADING_RE.match(remainder)
        if match is None:
            continue
        content = remainder[match.end() :].strip()
        if not content:
            continue
        delimiter = remainder[match.start() : match.end()].strip()
        return f"{text[: len(heading)]}{delimiter}", content
    return None


def format_sectioned(
    lines: Sequence[OcrLine],
    headings: Sequence[str],
) -> tuple[str, bool]:
    """Format rows and insert blank lines before existing printed headings.

    Inline headings followed by a colon and content are split into two lines
    while preserving the printed delimiter and every non-whitespace character.
    The returned boolean says whether at least one heading was recognized.
    """
    output: list[str] = []
    found_heading = False

    for row in group_rows(lines):
        text = join_row_text(row)
        if not text:
            continue
        split = _split_inline_heading(text, headings)
        pieces = (split[0], split[1]) if split is not None else (text,)
        for piece in pieces:
            if _is_heading_line(piece, headings):
                found_heading = True
                if output:
                    output.append("")
            output.append(piece)

    return "\n".join(output), found_heading
