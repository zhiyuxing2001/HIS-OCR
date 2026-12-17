from __future__ import annotations

from pathlib import Path

from his_ocr.modes import RecognitionMode
from his_ocr.report import ReportTextBuilder, load_report_config
from his_ocr.report.table_grid import detect_table_grid
from tests.support.lines import make_line, make_page
from tests.support.synthetic import lab_report_image, simple_text_image


def test_table_grid_detects_ruled_table_only() -> None:
    grid = detect_table_grid(lab_report_image())

    assert grid is not None
    assert len(grid.columns) == 5
    assert len(grid.rows) == 5
    assert detect_table_grid(simple_text_image()) is None


def test_grid_header_can_span_two_rows(project_root: Path) -> None:
    image = lab_report_image()
    builder = ReportTextBuilder(load_report_config(project_root / "config"))
    lines = [
        make_line("项目", 30, 160, width=60),
        make_line("结果", 300, 160, width=60),
        make_line("单位", 500, 160, width=60),
        make_line("参考", 690, 160, width=60),
        make_line("提示", 870, 160, width=60),
        make_line("区间", 690, 220, width=60),
        make_line("WBC", 30, 280, width=80),
        make_line("12", 300, 280, width=60),
        make_line("*10^8/L", 500, 280, width=120),
        make_line("↑", 870, 280, width=30),
    ]

    result = builder.build(
        make_page(lines),
        RecognitionMode.LAB_REPORT,
        image=image,
    )

    assert result.text == "WBC 12*10^8/L↑"
    assert result.warnings == ()
