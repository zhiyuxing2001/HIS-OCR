"""Data exchanged between the UI controller and the OCR worker."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..modes import InputSource
from ..ocr.types import OcrPage


@dataclass(frozen=True, slots=True)
class OcrJob:
    """One recognition request; image jobs and file jobs are exclusive."""

    request_id: int
    source: InputSource
    path: Path | None = None
    image: np.ndarray | None = None

    def __post_init__(self) -> None:
        if (self.path is None) == (self.image is None):
            raise ValueError("an OCR job requires exactly one of path or image")
        if self.image is not None and (
            not isinstance(self.image, np.ndarray)
            or self.image.ndim != 3
            or self.image.shape[2] != 3
            or self.image.dtype != np.uint8
        ):
            raise ValueError("an OCR job image must be a BGR uint8 array")


@dataclass(frozen=True, slots=True)
class OcrSuccess:
    request_id: int
    page: OcrPage
    image: np.ndarray
    source: InputSource
    path: Path | None
