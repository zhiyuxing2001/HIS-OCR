from __future__ import annotations

from pathlib import Path

import pytest

from his_ocr.modes import RecognitionMode
from his_ocr.report import ReportTextBuilder, load_report_config
from tests.support.lines import make_line, make_page

HEADER_TOP = 100
HEADER_HEIGHT = 30


def _header_lines() -> list:
    return [
        make_line("项目", 20, HEADER_TOP, width=60, height=HEADER_HEIGHT),
        make_line("结果", 300, HEADER_TOP, width=60, height=HEADER_HEIGHT),
        make_line("单位", 500, HEADER_TOP, width=60, height=HEADER_HEIGHT),
        make_line("参考区间", 690, HEADER_TOP, width=120, height=HEADER_HEIGHT),
        make_line("提示", 870, HEADER_TOP, width=60, height=HEADER_HEIGHT),
    ]


def _row_lines(
    index: int, name: str, value: str, unit: str, reference: str, flag: str = ""
) -> list:
    top = 160 + index * 60
    lines = [
        make_line(name, 20, top, width=80),
        make_line(value, 300, top, width=60),
        make_line(unit, 500, top, width=120),
        make_line(reference, 690, top, width=120),
    ]
    if flag:
        lines.append(make_line(flag, 870, top, width=30))
    return lines


@pytest.fixture(scope="module")
def builder(project_root: Path) -> ReportTextBuilder:
    return ReportTextBuilder(load_report_config(project_root / "config"))


def test_lab_mode_formats_indicator_lines(builder: ReportTextBuilder) -> None:
    lines = [
        make_line("检验报告单", 20, 20, width=140, height=36),
        *_header_lines(),
        *_row_lines(0, "WBC", "12", "*10^8/L", "4.0-10.0", "↑"),
        *_row_lines(1, "RBC", "4.5", "*10^12/L", "3.5-5.5"),
        *_row_lines(2, "PLT", "210", "*10^9/L", "100-300"),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text == ("WBC 12*10^8/L↑\nRBC 4.5*10^12/L\nPLT 210*10^9/L")
    assert result.warnings == ()
    assert "参考区间" not in result.text
    assert "4.0-10.0" not in result.text


def test_group_heading_without_result_is_preserved(builder: ReportTextBuilder) -> None:
    lines = [
        *_header_lines(),
        make_line("血常规", 20, 160, width=100),
        *_row_lines(1, "WBC", "12", "*10^8/L", "4.0-10.0", "↑"),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text == "血常规\nWBC 12*10^8/L↑"
    assert result.warnings == ()


def test_centered_group_heading_is_preserved(builder: ReportTextBuilder) -> None:
    lines = [
        *_header_lines(),
        make_line("血常规", 300, 160, width=100),
        *_row_lines(1, "WBC", "12", "*10^8/L", "4.0-10.0", "↑"),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text == "血常规\nWBC 12*10^8/L↑"
    assert result.warnings == ()


def test_row_without_result_is_kept_as_raw_text_with_warning(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        *_header_lines(),
        make_line("WBC", 20, 160, width=80),
        make_line("↑", 870, 160, width=30),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text == "WBC ↑"
    assert [warning.code for warning in result.warnings] == ["lab_unparsed_row"]


def test_lab_mode_falls_back_to_generic_text_when_no_table(
    builder: ReportTextBuilder,
) -> None:
    page = make_page([make_line("通用文本", 30, 30, width=120)])

    result = builder.build(page, RecognitionMode.LAB_REPORT)

    assert result.text == "通用文本"
    assert [warning.code for warning in result.warnings] == ["lab_no_table"]


def test_lab_mode_falls_back_when_header_has_no_data_rows(
    builder: ReportTextBuilder,
) -> None:
    page = make_page(_header_lines())

    result = builder.build(page, RecognitionMode.LAB_REPORT)

    assert "项目" in result.text
    assert [warning.code for warning in result.warnings] == ["lab_no_rows"]


def test_duplicate_column_roles_trigger_safe_fallback(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        *_header_lines(),
        make_line("检验项目", 150, HEADER_TOP, width=100, height=HEADER_HEIGHT),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert [warning.code for warning in result.warnings] == [
        "lab_ambiguous_columns",
        "lab_no_table",
    ]
    assert "项目" in result.text


def test_split_header_fragments_are_reassembled(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        make_line("项", 20, HEADER_TOP, width=30, height=HEADER_HEIGHT),
        make_line("目", 52, HEADER_TOP, width=30, height=HEADER_HEIGHT),
        make_line("结", 300, HEADER_TOP, width=30, height=HEADER_HEIGHT),
        make_line("果", 332, HEADER_TOP, width=30, height=HEADER_HEIGHT),
        make_line("单位", 500, HEADER_TOP, width=60, height=HEADER_HEIGHT),
        make_line("参", 690, HEADER_TOP, width=30, height=HEADER_HEIGHT),
        make_line("考", 722, HEADER_TOP, width=30, height=HEADER_HEIGHT),
        make_line("区", 754, HEADER_TOP, width=30, height=HEADER_HEIGHT),
        make_line("间", 786, HEADER_TOP, width=30, height=HEADER_HEIGHT),
        make_line("提示", 870, HEADER_TOP, width=60, height=HEADER_HEIGHT),
        *_row_lines(0, "WBC", "12", "*10^8/L", "4.0-10.0", "↑"),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text == "WBC 12*10^8/L↑"
    assert result.warnings == ()


def test_configured_ignored_column_does_not_force_raw_fallback(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        *_header_lines(),
        make_line("序号", 930, HEADER_TOP, width=50, height=HEADER_HEIGHT),
        *_row_lines(0, "WBC", "12", "*10^8/L", "4.0-10.0", "↑"),
        make_line("1", 940, 160, width=20),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text == "WBC 12*10^8/L↑"
    assert result.warnings == ()


def test_unrecognized_item_only_row_is_preserved_with_warning(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        *_header_lines(),
        make_line("未知项目", 20, 160, width=120),
        make_line("另一个未知项目", 20, 220, width=140),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text == "未知项目\n另一个未知项目"
    assert [warning.code for warning in result.warnings] == ["lab_unparsed_row"]
    assert "第 1、2 行" in result.warnings[0].message


def test_wrapped_item_name_is_merged_with_the_following_result_row(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        *_header_lines(),
        make_line("白细胞", 20, 160, width=80),
        make_line("12", 300, 190, width=60),
        make_line("*10^8/L", 500, 190, width=120),
        make_line("4.0-10.0", 690, 190, width=120),
        make_line("↑", 870, 190, width=30),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text == "白细胞 12*10^8/L↑"
    assert result.warnings == ()


def test_unknown_extra_column_preserves_raw_row_with_one_warning(
    builder: ReportTextBuilder,
) -> None:
    lines = [
        *_header_lines(),
        make_line("方法", 930, HEADER_TOP, width=50, height=HEADER_HEIGHT),
        *_row_lines(0, "WBC", "12", "*10^8/L", "4.0-10.0", "↑"),
        make_line("免疫法", 930, 160, width=60),
    ]

    result = builder.build(make_page(lines), RecognitionMode.LAB_REPORT)

    assert result.text.startswith("WBC 12")
    assert "免疫法" in result.text
    assert [warning.code for warning in result.warnings] == ["lab_unknown_column"]
