"""Build the plain-text result for each recognition mode."""

from __future__ import annotations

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

    def build(self, page: OcrPage, mode: RecognitionMode) -> TextResult:
        if page.is_empty:
            return TextResult(
                mode=mode,
                text="",
                warnings=(ReportWarning("empty_ocr", "未识别到可用文字。"),),
            )

        if mode is RecognitionMode.GENERAL:
            return TextResult(mode=mode, text=format_generic(page.lines))

        if mode is RecognitionMode.EXAM_REPORT:
            return self._build_sectioned(page, mode, self.config.exam_headings)

        if mode is RecognitionMode.MEDICAL_RECORD:
            return self._build_sectioned(
                page, mode, self.config.medical_record_headings
            )

        if mode is RecognitionMode.LAB_REPORT:
            return self._build_lab(page)

        raise ValueError(f"unsupported recognition mode: {mode}")

    def _build_sectioned(
        self,
        page: OcrPage,
        mode: RecognitionMode,
        headings: tuple[str, ...],
    ) -> TextResult:
        text, found_heading = format_sectioned(page.lines, headings)
        if found_heading:
            return TextResult(mode=mode, text=text)
        return TextResult(
            mode=mode,
            text=format_generic(page.lines),
            warnings=(
                ReportWarning(
                    "section_fallback",
                    "未识别到可分段标题，已按通用文本输出。",
                ),
            ),
        )

    def _build_lab(self, page: OcrPage) -> TextResult:
        extraction = extract_lab_table(page.lines, self.config.lab_columns)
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
                ),
            )
        return TextResult(
            mode=RecognitionMode.LAB_REPORT,
            text="\n".join(extraction.rows),
            warnings=extraction.warnings,
        )
