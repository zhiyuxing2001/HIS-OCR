"""Read-only report text profiles.

The profiles contain recognition vocabulary only: section headings and
laboratory column labels. They never contain patient data.
"""

from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path

REPORT_CONFIG_FILENAME = "report_profiles.ini"


class ReportConfigError(RuntimeError):
    """Raised when the read-only report profile file is missing or invalid."""


@dataclass(frozen=True, slots=True)
class LabColumnProfile:
    item: tuple[str, ...]
    result: tuple[str, ...]
    unit: tuple[str, ...]
    flag: tuple[str, ...]
    reference: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReportConfig:
    exam_headings: tuple[str, ...]
    medical_record_headings: tuple[str, ...]
    lab_columns: LabColumnProfile


def _parse_list(value: str, label: str) -> tuple[str, ...]:
    items: list[str] = []
    seen: set[str] = set()
    for raw in value.replace("\n", ",").split(","):
        item = raw.strip()
        if item and item not in seen:
            items.append(item)
            seen.add(item)
    if not items:
        raise ReportConfigError(f"{label} 不能为空")
    return tuple(items)


def load_report_config(config_dir: Path) -> ReportConfig:
    """Load section headings and laboratory column labels from an INI file."""
    path = Path(config_dir) / REPORT_CONFIG_FILENAME
    if not path.is_file():
        raise ReportConfigError(f"报告配置文件不存在: {path}")

    parser = configparser.ConfigParser(interpolation=None)
    try:
        with path.open("r", encoding="utf-8") as handle:
            parser.read_file(handle)
    except (OSError, UnicodeError, configparser.Error) as exc:
        raise ReportConfigError(f"无法读取报告配置文件: {exc}") from exc

    try:
        exam_headings = _parse_list(
            parser.get("exam_sections", "headings"), "exam_sections.headings"
        )
        medical_record_headings = _parse_list(
            parser.get("medical_record_sections", "headings"),
            "medical_record_sections.headings",
        )
        lab_columns = LabColumnProfile(
            item=_parse_list(parser.get("lab_columns", "item"), "lab_columns.item"),
            result=_parse_list(
                parser.get("lab_columns", "result"), "lab_columns.result"
            ),
            unit=_parse_list(parser.get("lab_columns", "unit"), "lab_columns.unit"),
            flag=_parse_list(parser.get("lab_columns", "flag"), "lab_columns.flag"),
            reference=_parse_list(
                parser.get("lab_columns", "reference"), "lab_columns.reference"
            ),
        )
    except configparser.Error as exc:
        raise ReportConfigError(f"报告配置文件缺少必要字段: {exc}") from exc

    return ReportConfig(
        exam_headings=exam_headings,
        medical_record_headings=medical_record_headings,
        lab_columns=lab_columns,
    )
