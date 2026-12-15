from __future__ import annotations

from pathlib import Path

import pytest

from his_ocr.report.config import ReportConfigError, load_report_config


def test_project_report_profiles_load(project_root: Path) -> None:
    config = load_report_config(project_root / "config")

    assert "检查所见" in config.exam_headings
    assert "主诉" in config.medical_record_headings
    assert "项目" in config.lab_columns.item
    assert "结果" in config.lab_columns.result
    assert "单位" in config.lab_columns.unit
    assert "提示" in config.lab_columns.flag
    assert "参考区间" in config.lab_columns.reference


def test_missing_report_profiles_raise(tmp_path: Path) -> None:
    with pytest.raises(ReportConfigError):
        load_report_config(tmp_path)
