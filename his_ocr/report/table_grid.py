"""Optional table-line geometry used as an extra clue for laboratory tables."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

import cv2
import numpy as np

_MIN_BAND_SIZE = 8.0
_RULE_MERGE_DISTANCE = 3.0
_MIN_RULE_THRESHOLD = 20.0
_RULE_THRESHOLD_RATIO = 0.25


@dataclass(frozen=True, slots=True)
class TextBand:
    start: float
    end: float

    @property
    def center(self) -> float:
        return (self.start + self.end) / 2.0


@dataclass(frozen=True, slots=True)
class LabTableGrid:
    columns: tuple[TextBand, ...]
    rows: tuple[TextBand, ...]


def _find_rule_positions(projection: np.ndarray) -> list[float]:
    maximum = int(projection.max(initial=0))
    if maximum <= 0:
        return []
    threshold = max(_MIN_RULE_THRESHOLD, maximum * _RULE_THRESHOLD_RATIO)
    positions: list[float] = []
    start: int | None = None
    for index, value in enumerate(projection):
        if value >= threshold:
            if start is None:
                start = index
        elif start is not None:
            positions.append((start + index - 1) / 2.0)
            start = None
    if start is not None:
        positions.append((start + len(projection) - 1) / 2.0)
    return positions


def _merge_positions(positions: list[float]) -> list[float]:
    merged: list[float] = []
    for position in sorted(positions):
        if merged and position - merged[-1] <= _RULE_MERGE_DISTANCE:
            merged[-1] = (merged[-1] + position) / 2.0
            continue
        merged.append(position)
    return merged


def _bands(positions: list[float]) -> tuple[TextBand, ...]:
    unique = _merge_positions(positions)
    return tuple(
        TextBand(start, end)
        for start, end in pairwise(unique)
        if end - start >= _MIN_BAND_SIZE
    )


def _to_gray(image: np.ndarray) -> np.ndarray | None:
    if not isinstance(image, np.ndarray) or image.size == 0:
        return None
    if image.ndim == 2:
        return image
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if image.ndim == 3 and image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    return None


def detect_table_grid(image: np.ndarray | None) -> LabTableGrid | None:
    """Detect a ruled table and return its column/row bands, if reliable enough.

    A missing grid is a normal outcome. Callers must fall back to pure OCR
    geometry; the image is only auxiliary evidence.
    """
    gray = _to_gray(image) if image is not None else None
    if gray is None:
        return None
    height, width = gray.shape[:2]
    if height < 48 or width < 80:
        return None

    otsu_threshold, _ = cv2.threshold(
        gray,
        0,
        255,
        cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU,
    )
    threshold_value = otsu_threshold
    if float(np.median(gray)) > 220.0:
        threshold_value = max(threshold_value, 200.0)
    _, binary = cv2.threshold(
        gray,
        threshold_value,
        255,
        cv2.THRESH_BINARY_INV,
    )
    horizontal_size = max(16, width // 20)
    vertical_size = max(16, height // 20)
    horizontal_kernel = np.ones((1, horizontal_size), dtype=np.uint8)
    vertical_kernel = np.ones((vertical_size, 1), dtype=np.uint8)
    horizontal = cv2.morphologyEx(
        binary,
        cv2.MORPH_OPEN,
        horizontal_kernel,
    )
    vertical = cv2.morphologyEx(
        binary,
        cv2.MORPH_OPEN,
        vertical_kernel,
    )

    horizontal_positions = _find_rule_positions(np.count_nonzero(horizontal, axis=1))
    vertical_positions = _find_rule_positions(np.count_nonzero(vertical, axis=0))
    columns = _bands(vertical_positions)
    rows = _bands(horizontal_positions)
    if len(columns) < 2 or len(rows) < 2:
        return None
    return LabTableGrid(columns=columns, rows=rows)
