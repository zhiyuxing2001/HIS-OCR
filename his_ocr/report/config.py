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
    ignore: tuple[str, ...] = ()
    name: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ReportConfig:
    exam_headings: tuple[str, ...]
    medical_record_headings: tuple[str, ...]
    lab_columns: LabColumnProfile
    lab_group_headings: tuple[str, ...] = ()
    low_confidence_threshold: float = 0.75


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


def _parse_optional_list(value: str) -> tuple[str, ...]:
    items: list[str] = []
    seen: set[str] = set()
    for raw in value.replace("\n", ",").split(","):
        item = raw.strip()
        if item and item not in seen:
            items.append(item)
            seen.add(item)
    return tuple(items)


def _parse_confidence_threshold(value: str) -> float:
    try:
        threshold = float(value)
    except ValueError as exc:
        raise ReportConfigError("quality.low_confidence_threshold 必须是数字") from exc
    if not 0.0 <= threshold <= 1.0:
        raise ReportConfigError("quality.low_confidence_threshold 必须在 0 到 1 之间")
    return threshold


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
            ignore=_parse_optional_list(
                parser.get("lab_columns", "ignore", fallback="")
            ),
            name=_parse_optional_list(parser.get("lab_columns", "name", fallback="")),
        )
        lab_group_headings = _parse_optional_list(
            parser.get("lab_groups", "headings", fallback="")
        )
        low_confidence_threshold = _parse_confidence_threshold(
            parser.get(
                "quality",
                "low_confidence_threshold",
                fallback="0.75",
            )
        )
    except configparser.Error as exc:
        raise ReportConfigError(f"报告配置文件缺少必要字段: {exc}") from exc

    return ReportConfig(
        exam_headings=exam_headings,
        medical_record_headings=medical_record_headings,
        lab_columns=lab_columns,
        lab_group_headings=lab_group_headings,
        low_confidence_threshold=low_confidence_threshold,
    )
