"""Geometry helpers for turning detected OCR lines into visual rows."""

from __future__ import annotations

from collections.abc import Sequence

from ..ocr.types import OcrLine


def group_rows(lines: Sequence[OcrLine]) -> list[list[OcrLine]]:
    """Group lines that share a visual row and sort each row left to right."""
    usable = [line for line in lines if line.text.strip()]
    if not usable:
        return []

    rows: list[list[OcrLine]] = []
    bounds: list[tuple[float, float]] = []

    for line in sorted(usable, key=lambda item: (item.center_y, item.left)):
        best_index = -1
        best_ratio = 0.0
        for index, (row_top, row_bottom) in enumerate(bounds):
            overlap = min(row_bottom, line.bottom) - max(row_top, line.top)
            min_height = min(row_bottom - row_top, line.height)
            if min_height <= 0:
                continue
            ratio = overlap / min_height
            if ratio > best_ratio:
                best_ratio = ratio
                best_index = index

        if best_index >= 0 and best_ratio >= 0.5:
            rows[best_index].append(line)
            top, bottom = bounds[best_index]
            bounds[best_index] = (min(top, line.top), max(bottom, line.bottom))
        else:
            rows.append([line])
            bounds.append((line.top, line.bottom))

    ordered_pairs = sorted(
        zip(rows, bounds),
        key=lambda pair: (pair[1][0], min(line.left for line in pair[0])),
    )
    return [
        sorted(row, key=lambda item: (item.left, item.top))
        for row, _bounds in ordered_pairs
    ]


def reading_order(lines: Sequence[OcrLine]) -> list[OcrLine]:
    """Flatten rows into top-to-bottom, left-to-right reading order."""
    ordered: list[OcrLine] = []
    for row in group_rows(lines):
        ordered.extend(row)
    return ordered
