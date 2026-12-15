"""Local OCR engine package."""

from __future__ import annotations

from .engine import OcrEngine, OcrEngineError
from .types import OcrLine, OcrPage

__all__ = ["OcrEngine", "OcrEngineError", "OcrLine", "OcrPage"]
