"""Conservative text normalization and visual-row reconstruction.

Only whitespace is changed here; the non-whitespace text produced by OCR is
never rewritten. CJK cleanup is intentionally limited to runs of
single-character OCR tokens, so normal word and field boundaries survive.
Mode-specific layouts decide which lines are part of the final result.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..ocr.types import OcrLine
from .layout import group_rows

_CJK_PUNCTUATION = "，。！？；：、（）【】《》〈〉「」『』〔〕“”‘’…—·"
_CJK_JOIN_GAP_RATIO = 0.5


def is_cjk_character(character: str) -> bool:
    """Return whether a character is a CJK ideograph or CJK punctuation."""
    if not character:
        return False
    code = ord(character)
    return (
        0x3400 <= code <= 0x4DBF
        or 0x4E00 <= code <= 0x9FFF
        or 0xF900 <= code <= 0xFAFF
        or 0x20000 <= code <= 0x2FA1F
        or character in _CJK_PUNCTUATION
    )


def normalize_text(text: str) -> str:
    """Collapse whitespace and remove spaces between CJK characters.

    Only runs made entirely of single-character CJK tokens are joined (for
    example ``检 查 所 见``). Spaces around standalone CJK punctuation are also
    removed. Word and field separators such as ``诊断意见 双肺``, as well as all
    Latin, numeric, unit, and identifier spacing, are preserved.
    """
    collapsed = " ".join(text.split())
    if not collapsed:
        return ""
    tokens = collapsed.split(" ")
    if len(tokens) == 1:
        return collapsed

    def is_single_cjk(token: str) -> bool:
        return len(token) == 1 and is_cjk_character(token)

    def is_cjk_punctuation(token: str) -> bool:
        return len(token) == 1 and token in _CJK_PUNCTUATION

    single_char = [
        is_single_cjk(token) and not is_cjk_punctuation(token) for token in tokens
    ]
    in_character_run = [False] * len(tokens)
    start = 0
    while start < len(tokens):
        if not single_char[start]:
            start += 1
            continue
        end = start
        while end < len(tokens) and single_char[end]:
            end += 1
        if end - start >= 2:
            for index in range(start, end):
                in_character_run[index] = True
        start = end

    def should_drop_space(left: str, right: str) -> bool:
        if is_single_cjk(left) and is_single_cjk(right):
            return True
        if is_cjk_punctuation(left) or is_cjk_punctuation(right):
            return any(character.isalpha() for character in left + right)
        return False

    parts = [tokens[0]]
    for index in range(1, len(tokens)):
        previous, current = tokens[index - 1], tokens[index]
        drop_space = should_drop_space(previous, current)
        if not drop_space and (in_character_run[index - 1] or in_character_run[index]):
            drop_space = is_cjk_character(previous[-1]) and is_cjk_character(current[0])
        if not drop_space:
            parts.append(" ")
        parts.append(current)
    return "".join(parts)


def _should_join_without_space(
    previous: OcrLine,
    current: OcrLine,
    previous_text: str,
    current_text: str,
) -> bool:
    if not previous_text or not current_text:
        return False
    if not (is_cjk_character(previous_text[-1]) and is_cjk_character(current_text[0])):
        return False
    gap = current.left - previous.right
    height = min(previous.height, current.height)
    if height <= 0:
        return False
    return gap <= height * _CJK_JOIN_GAP_RATIO


def join_row_text(row: Sequence[OcrLine]) -> str:
    """Join OCR fragments of one visual row in reading order."""
    fragments: list[tuple[str, OcrLine]] = []
    for line in sorted(row, key=lambda item: (item.left, item.top)):
        text = normalize_text(line.text)
        if text:
            fragments.append((text, line))
    if not fragments:
        return ""

    parts = [fragments[0][0]]
    previous_text, previous_line = fragments[0]
    for text, line in fragments[1:]:
        if not _should_join_without_space(
            previous_line,
            line,
            previous_text,
            text,
        ):
            parts.append(" ")
        parts.append(text)
        previous_text, previous_line = text, line
    return "".join(parts)


def format_visual_rows(lines: Sequence[OcrLine]) -> str:
    """Render OCR lines as text rows, joining fragments from the same row."""
    rendered = [join_row_text(row) for row in group_rows(lines)]
    return "\n".join(text for text in rendered if text)
