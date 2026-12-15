"""Plain-text report result types."""

from __future__ import annotations

from dataclasses import dataclass

from ..modes import RecognitionMode


@dataclass(frozen=True, slots=True)
class ReportWarning:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class TextResult:
    mode: RecognitionMode
    text: str
    warnings: tuple[ReportWarning, ...] = ()
