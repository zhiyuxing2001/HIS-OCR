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
    assert "项目" in config.lab_columns.item
    assert "中文名称" in config.lab_columns.name
    assert "中文名称" not in config.lab_columns.item
    assert "序号" in config.lab_columns.ignore
    assert "血常规" in config.lab_group_headings
    assert config.low_confidence_threshold == pytest.approx(0.75)
    assert "超声提示" in config.exam_headings
    assert "过敏史" in config.medical_record_headings


def test_missing_report_profiles_raise(tmp_path: Path) -> None:
    with pytest.raises(ReportConfigError):
        load_report_config(tmp_path)


def _write_minimal_config(path: Path, extra: str = "") -> None:
    path.mkdir()
    (path / "report_profiles.ini").write_text(
        "[exam_sections]\n"
        "headings = 检查所见\n"
        "[medical_record_sections]\n"
        "headings = 主诉\n"
        "[lab_columns]\n"
        "item = 项目\n"
        "result = 结果\n"
        "unit = 单位\n"
        "flag = 提示\n"
        "reference = 参考区间\n"
        f"{extra}",
        encoding="utf-8",
    )


def test_optional_profile_sections_default_when_absent(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    _write_minimal_config(config_dir)

    config = load_report_config(config_dir)

    assert config.lab_columns.ignore == ()
    assert config.lab_group_headings == ()
    assert config.low_confidence_threshold == pytest.approx(0.75)


@pytest.mark.parametrize("value", ["high", "1.5", "-0.1"])
def test_invalid_low_confidence_threshold_raises(tmp_path: Path, value: str) -> None:
    config_dir = tmp_path / "config"
    _write_minimal_config(
        config_dir,
        f"[quality]\nlow_confidence_threshold = {value}\n",
    )

    with pytest.raises(ReportConfigError):
        load_report_config(config_dir)
