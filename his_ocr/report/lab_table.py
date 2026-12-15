"""Convert a detected laboratory table into indicator/result text lines.

This M1 implementation reconstructs columns from OCR header geometry. It never
guesses missing values, units, or flags: unreliable rows are preserved as raw
text with a warning.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from ..ocr.types import OcrLine
from .config import LabColumnProfile
from .layout import group_rows
from .types import ReportWarning

_HEADER_NOISE = str.maketrans("", "", " \t\r\n\u3000:：()（）[]【】")
_ROLE_ORDER = ("item", "result", "unit", "flag", "reference")


@dataclass(frozen=True, slots=True)
class LabTableExtraction:
    table_found: bool
    rows: tuple[str, ...] = ()
    warnings: tuple[ReportWarning, ...] = ()


@dataclass(frozen=True, slots=True)
class _Column:
    role: str
    center_x: float


def _normalise_label(text: str) -> str:
    return text.translate(_HEADER_NOISE).casefold()


def _alias_map(profile: LabColumnProfile) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for role in _ROLE_ORDER:
        for alias in getattr(profile, role):
            normalized = _normalise_label(alias)
            if normalized:
                mapping.setdefault(normalized, role)
    return mapping


def _compose_result(value: str, unit: str, flag: str) -> str:
    rendered = value.strip()
    unit = unit.strip()
    flag = flag.strip()
    if unit and not rendered.endswith(unit):
        rendered += unit
    if flag and not rendered.endswith(flag):
        rendered += flag
    return rendered


def _join_cell(lines: Sequence[OcrLine]) -> str:
    ordered = sorted(lines, key=lambda line: (line.top, line.left))
    return "".join(line.text.strip() for line in ordered)


def _join_raw_row(lines: Sequence[OcrLine]) -> str:
    ordered = sorted(lines, key=lambda line: (line.left, line.top))
    return " ".join(line.text.strip() for line in ordered if line.text.strip())


def _column_for_x(center_x: float, centers: Sequence[float]) -> int:
    boundaries = [(left + right) / 2.0 for left, right in pairwise(centers)]
    return bisect_right(boundaries, center_x)


def extract_lab_table(
    lines: Sequence[OcrLine],
    profile: LabColumnProfile,
) -> LabTableExtraction:
    """Extract compact test rows from a laboratory table, or report no table."""
    rows = group_rows(lines)
    if not rows:
        return LabTableExtraction(table_found=False)

    aliases = _alias_map(profile)
    header_index: int | None = None
    header_matches: list[tuple[OcrLine, str | None]] = []

    for index, row in enumerate(rows):
        matches = [(line, aliases.get(_normalise_label(line.text))) for line in row]
        roles = {role for _line, role in matches if role is not None}
        if "item" in roles and "result" in roles:
            header_index = index
            header_matches = matches
            break

    if header_index is None:
        return LabTableExtraction(table_found=False)

    role_counts: dict[str, int] = defaultdict(int)
    for _line, role in header_matches:
        if role is not None:
            role_counts[role] += 1
    duplicated = [role for role, count in role_counts.items() if count > 1]
    if duplicated:
        return LabTableExtraction(
            table_found=False,
            warnings=(
                ReportWarning(
                    "lab_ambiguous_columns",
                    "检验表存在重复的列标题，已按通用文本输出。",
                ),
            ),
        )

    header_sorted = sorted(header_matches, key=lambda pair: pair[0].center_x)
    columns: list[_Column] = []
    for index, (line, role) in enumerate(header_sorted):
        columns.append(
            _Column(
                role=role or f"unknown_{index}",
                center_x=line.center_x,
            )
        )
    centers = [column.center_x for column in columns]
    unknown_roles = {
        column.role for column in columns if column.role.startswith("unknown_")
    }

    warnings: list[ReportWarning] = []
    output_rows: list[str] = []

    for row_number, row in enumerate(rows[header_index + 1 :], start=1):
        cells: dict[str, list[OcrLine]] = defaultdict(list)
        for line in row:
            column = columns[_column_for_x(line.center_x, centers)]
            cells[column.role].append(line)

        unknown_data = [line for role in unknown_roles for line in cells.get(role, [])]
        item = _join_cell(cells.get("item", ()))
        value = _join_cell(cells.get("result", ()))
        unit = _join_cell(cells.get("unit", ()))
        flag = _join_cell(cells.get("flag", ()))
        reference = _join_cell(cells.get("reference", ()))

        if unknown_data:
            output_rows.append(_join_raw_row(row))
            warnings.append(
                ReportWarning(
                    "lab_unknown_column",
                    f"检验表第 {row_number} 行包含未识别的列，已保留原始行文本。",
                )
            )
            continue

        if item and value:
            output_rows.append(f"{item} {_compose_result(value, unit, flag)}".rstrip())
            continue

        if item and not value and not (unit or flag or reference):
            # A row containing only an item cell is normally a group heading.
            continue

        if item or value or unit or flag or reference:
            output_rows.append(_join_raw_row(row))
            warnings.append(
                ReportWarning(
                    "lab_unparsed_row",
                    f"检验表第 {row_number} 行字段不完整，已保留原始行文本。",
                )
            )

    return LabTableExtraction(
        table_found=True,
        rows=tuple(output_rows),
        warnings=tuple(warnings),
    )
