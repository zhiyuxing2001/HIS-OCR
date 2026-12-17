from __future__ import annotations

from pathlib import Path

import pytest

from his_ocr.modes import (
    DEFAULT_INPUT_SOURCE,
    DEFAULT_MODE,
    INPUT_SOURCE_DISPLAY_NAMES,
    MODE_DISPLAY_NAMES,
    InputSource,
    RecognitionMode,
)
from his_ocr.report import ReportTextBuilder, load_report_config
from tests.support.lines import make_line, make_page


@pytest.fixture(scope="module")
def builder(project_root: Path) -> ReportTextBuilder:
    return ReportTextBuilder(load_report_config(project_root / "config"))


def test_defaults_use_screenshot_and_general_mode() -> None:
    assert DEFAULT_MODE is RecognitionMode.GENERAL
    assert DEFAULT_INPUT_SOURCE is InputSource.SCREENSHOT


def test_display_labels_match_product_language() -> None:
    assert MODE_DISPLAY_NAMES == {
        RecognitionMode.GENERAL: "通用识别",
        RecognitionMode.EXAM_REPORT: "检查报告识别",
        RecognitionMode.LAB_REPORT: "检验报告识别",
        RecognitionMode.MEDICAL_RECORD: "病历识别",
    }
    assert INPUT_SOURCE_DISPLAY_NAMES == {
        InputSource.SCREENSHOT: "截图",
        InputSource.FILE_UPLOAD: "上传",
    }


def test_general_mode_sorts_into_visual_rows(builder: ReportTextBuilder) -> None:
    page = make_page(
        [
            make_line("right", 300, 20),
            make_line("bottom", 20, 80),
            make_line("left", 20, 20),
        ]
    )

    result = builder.build(page, RecognitionMode.GENERAL)

    assert result.text == "left right\nbottom"
    assert result.warnings == ()


def test_exam_mode_keeps_text_and_adds_heading_breaks(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        make_line("检查报告", 20, 10, width=120),
        make_line("检查所见", 20, 70, width=100),
        make_line("肝脏形态大小正常。", 20, 110, width=260),
        make_line("诊断意见", 20, 190, width=100),
        make_line("肝胆超声未见明显异常。", 20, 230, width=320),
    ]
    page = make_page(lines)

    result = builder.build(page, RecognitionMode.EXAM_REPORT)

    assert result.text == (
        "检查报告\n\n检查所见\n肝脏形态大小正常。\n\n诊断意见\n肝胆超声未见明显异常。"
    )
    assert result.warnings == ()
    assert result.text.replace("\n", "") == builder.build(
        page, RecognitionMode.GENERAL
    ).text.replace("\n", "")


def test_exam_mode_accepts_a_colon_after_heading(
    builder: ReportTextBuilder,
) -> None:
    page = make_page([make_line("检查所见：双肺纹理增多。", 20, 20, width=320)])

    result = builder.build(page, RecognitionMode.EXAM_REPORT)

    assert result.text == "检查所见：\n双肺纹理增多。"
    assert result.warnings == ()


def test_medical_record_mode_uses_record_headings(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        make_line("主诉", 20, 20, width=80),
        make_line("咳嗽三天。", 20, 60, width=150),
        make_line("现病史", 20, 130, width=100),
        make_line("患者三天前受凉后出现咳嗽。", 20, 170, width=300),
    ]

    result = builder.build(make_page(lines), RecognitionMode.MEDICAL_RECORD)

    assert result.text == ("主诉\n咳嗽三天。\n\n现病史\n患者三天前受凉后出现咳嗽。")
    assert result.warnings == ()


def test_heading_prefix_inside_a_sentence_is_not_a_heading(
    builder: ReportTextBuilder,
) -> None:
    page = make_page([make_line("主诉咳嗽三天", 20, 20, width=200)])

    result = builder.build(page, RecognitionMode.MEDICAL_RECORD)

    assert result.text == "主诉咳嗽三天"
    assert [warning.code for warning in result.warnings] == ["section_fallback"]


def test_exam_and_record_modes_fall_back_without_headings(
    builder: ReportTextBuilder,
) -> None:
    simple_page = make_page([make_line("第一行", 20, 20, width=100)])

    for mode in (RecognitionMode.EXAM_REPORT, RecognitionMode.MEDICAL_RECORD):
        result = builder.build(simple_page, mode)
        assert result.text == "第一行"
        assert [warning.code for warning in result.warnings] == ["section_fallback"]


def test_empty_ocr_has_a_warning(builder: ReportTextBuilder) -> None:
    result = builder.build(make_page(()), RecognitionMode.GENERAL)

    assert result.text == ""
    assert [warning.code for warning in result.warnings] == ["empty_ocr"]


def test_low_confidence_lines_produce_one_aggregated_warning(
    builder: ReportTextBuilder,
) -> None:
    page = make_page(
        [
            make_line("低置信度", 20, 20, confidence=0.4),
            make_line("边界置信度", 20, 80, confidence=0.75),
            make_line("另一行", 20, 140, confidence=0.6),
        ]
    )

    result = builder.build(page, RecognitionMode.GENERAL)

    assert result.text == "低置信度\n边界置信度\n另一行"
    assert [warning.code for warning in result.warnings] == ["low_confidence"]
    assert "2 行" in result.warnings[0].message
    assert "0.40" in result.warnings[0].message
