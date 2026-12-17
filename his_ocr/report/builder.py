"""Build the plain-text result for each recognition mode."""

from __future__ import annotations

import numpy as np

from ..modes import RecognitionMode
from ..ocr.types import OcrPage
from .config import ReportConfig
from .generic import format_generic
from .lab_table import extract_lab_table
from .section_text import format_sectioned
from .types import ReportWarning, TextResult


class ReportTextBuilder:
    """Select the correct plain-text layout for a recognition mode."""

    def __init__(self, config: ReportConfig) -> None:
        self.config = config

    def build(
        self,
        page: OcrPage,
        mode: RecognitionMode,
        *,
        image: np.ndarray | None = None,
    ) -> TextResult:
        if page.is_empty:
            return TextResult(
                mode=mode,
                text="",
                warnings=(ReportWarning("empty_ocr", "未识别到可用文字。"),),
            )

        confidence_warnings = self._confidence_warnings(page)

        if mode is RecognitionMode.GENERAL:
            return TextResult(
                mode=mode,
                text=format_generic(page.lines),
                warnings=confidence_warnings,
            )

        if mode is RecognitionMode.EXAM_REPORT:
            return self._build_sectioned(
                page,
                mode,
                self.config.exam_headings,
                confidence_warnings,
            )

        if mode is RecognitionMode.MEDICAL_RECORD:
            return self._build_sectioned(
                page,
                mode,
                self.config.medical_record_headings,
                confidence_warnings,
            )

        if mode is RecognitionMode.LAB_REPORT:
            return self._build_lab(
                page,
                image=image,
                confidence_warnings=confidence_warnings,
            )

        raise ValueError(f"unsupported recognition mode: {mode}")

    def _build_sectioned(
        self,
        page: OcrPage,
        mode: RecognitionMode,
        headings: tuple[str, ...],
        confidence_warnings: tuple[ReportWarning, ...],
    ) -> TextResult:
        text, found_heading = format_sectioned(page.lines, headings)
        if found_heading:
            return TextResult(
                mode=mode,
                text=text,
                warnings=confidence_warnings,
            )
        return TextResult(
            mode=mode,
            text=format_generic(page.lines),
            warnings=(
                ReportWarning(
                    "section_fallback",
                    "未识别到可分段标题，已按通用文本输出。",
                ),
                *confidence_warnings,
            ),
        )

    def _build_lab(
        self,
        page: OcrPage,
        *,
        image: np.ndarray | None = None,
        confidence_warnings: tuple[ReportWarning, ...] = (),
    ) -> TextResult:
        extraction = extract_lab_table(
            page.lines,
            self.config.lab_columns,
            group_headings=self.config.lab_group_headings,
            image=image,
        )
        if not extraction.table_found:
            return TextResult(
                mode=RecognitionMode.LAB_REPORT,
                text=format_generic(page.lines),
                warnings=(
                    *extraction.warnings,
                    ReportWarning(
                        "lab_no_table",
                        "未检测到可靠的检验表格，已按通用文本输出。",
                    ),
                    *confidence_warnings,
                ),
            )
        if not extraction.rows:
            return TextResult(
                mode=RecognitionMode.LAB_REPORT,
                text=format_generic(page.lines),
                warnings=(
                    *extraction.warnings,
                    ReportWarning(
                        "lab_no_rows",
                        "检验表未识别到可用数据行，已按通用文本输出。",
                    ),
                    *confidence_warnings,
                ),
            )
        return TextResult(
            mode=RecognitionMode.LAB_REPORT,
            text="\n".join(extraction.rows),
            warnings=(*extraction.warnings, *confidence_warnings),
        )

    def _confidence_warnings(
        self,
        page: OcrPage,
    ) -> tuple[ReportWarning, ...]:
        threshold = self.config.low_confidence_threshold
        low_confidence = [
            line
            for line in page.lines
            if line.text.strip() and line.confidence < threshold
        ]
        if not low_confidence:
            return ()
        lowest = min(line.confidence for line in low_confidence)
        return (
            ReportWarning(
                "low_confidence",
                f"检测到 {len(low_confidence)} 行识别置信度较低"
                f"（最低 {lowest:.2f}），请核对后再使用。",
            ),
        )
