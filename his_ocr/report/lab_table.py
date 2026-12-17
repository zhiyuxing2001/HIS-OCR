"""Convert a detected laboratory table into indicator/result text lines.

Columns are reconstructed from the printed header and optional table-line
geometry. The parser never guesses missing values, units, or flags: unreliable
rows are kept as raw text with warnings, and non-empty rows are never silently
dropped.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

import numpy as np

from ..ocr.types import OcrLine
from .config import LabColumnProfile
from .layout import group_rows
from .normalize import join_row_text, normalize_text
from .table_grid import LabTableGrid, TextBand, detect_table_grid
from .types import ReportWarning

_HEADER_NOISE = str.maketrans("", "", " \t\r\n\u3000:：()（）[]【】")
_ROLE_ORDER = ("item", "result", "unit", "flag", "reference", "ignore")
_HEADER_FRAGMENT_GAP_RATIO = 1.0
_ROW_CONTINUATION_GAP_RATIO = 1.5


@dataclass(frozen=True, slots=True)
class LabTableExtraction:
    table_found: bool
    rows: tuple[str, ...] = ()
    warnings: tuple[ReportWarning, ...] = ()


@dataclass(frozen=True, slots=True)
class _Column:
    role: str
    center_x: float


@dataclass(frozen=True, slots=True)
class _HeaderCell:
    role: str | None
    center_x: float


@dataclass(frozen=True, slots=True)
class _DataRow:
    item: str
    value: str
    unit: str
    flag: str
    reference: str
    unknown: tuple[OcrLine, ...]
    raw: str


def _normalise_label(text: str) -> str:
    return normalize_text(text).translate(_HEADER_NOISE).casefold()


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
    parts = [normalize_text(line.text) for line in ordered]
    return normalize_text(" ".join(part for part in parts if part))


def _column_for_x(center_x: float, centers: Sequence[float]) -> int:
    boundaries = [(left + right) / 2.0 for left, right in pairwise(centers)]
    return bisect_right(boundaries, center_x)


def _band_index(value: float, bands: Sequence[TextBand]) -> int | None:
    for index, band in enumerate(bands):
        if band.start <= value <= band.end:
            return index
    return None


def _fragments_are_connected(
    previous: OcrLine,
    current: OcrLine,
) -> bool:
    height = max(previous.height, current.height)
    if height <= 0:
        return False
    return current.left - previous.right <= height * _HEADER_FRAGMENT_GAP_RATIO


def _coalesced_header_cells(
    row: Sequence[OcrLine],
    aliases: dict[str, str],
) -> list[_HeaderCell]:
    fragments = [
        (line, normalize_text(line.text))
        for line in sorted(row, key=lambda item: (item.left, item.top))
        if normalize_text(line.text)
    ]
    cells: list[_HeaderCell] = []
    index = 0
    while index < len(fragments):
        matched: tuple[int, str] | None = None
        for end in range(len(fragments), index, -1):
            sequence = fragments[index:end]
            if len(sequence) > 1 and any(
                not _fragments_are_connected(left[0], right[0])
                for left, right in pairwise(sequence)
            ):
                continue
            combined = normalize_text("".join(text for _line, text in sequence))
            role = aliases.get(_normalise_label(combined))
            if role is not None:
                matched = (end, role)
                break
        if matched is None:
            line, _text = fragments[index]
            cells.append(_HeaderCell(role=None, center_x=line.center_x))
            index += 1
            continue
        end, role = matched
        sequence = fragments[index:end]
        left = min(line.left for line, _text in sequence)
        right = max(line.right for line, _text in sequence)
        cells.append(_HeaderCell(role=role, center_x=(left + right) / 2.0))
        index = end
    return cells


def _row_is_close(
    current: Sequence[OcrLine],
    following: Sequence[OcrLine],
) -> bool:
    if not current or not following:
        return False
    gap = min(line.top for line in following) - max(line.bottom for line in current)
    heights = sorted(line.height for line in (*current, *following) if line.height > 0)
    if not heights:
        return False
    median_height = heights[len(heights) // 2]
    return gap <= median_height * _ROW_CONTINUATION_GAP_RATIO


def _make_description(
    cells: Mapping[str, Sequence[OcrLine]],
    unknown_lines: Sequence[OcrLine],
    row_lines: Sequence[OcrLine],
) -> _DataRow:
    return _DataRow(
        item=_join_cell(cells.get("item", ())),
        value=_join_cell(cells.get("result", ())),
        unit=_join_cell(cells.get("unit", ())),
        flag=_join_cell(cells.get("flag", ())),
        reference=_join_cell(cells.get("reference", ())),
        unknown=tuple(unknown_lines),
        raw=join_row_text(row_lines),
    )


def _describe_row(
    row: Sequence[OcrLine],
    columns: Sequence[_Column],
    centers: Sequence[float],
    unknown_roles: set[str],
) -> _DataRow:
    cells: dict[str, list[OcrLine]] = defaultdict(list)
    for line in row:
        column = columns[_column_for_x(line.center_x, centers)]
        cells[column.role].append(line)
    unknown = tuple(line for role in unknown_roles for line in cells.get(role, ()))
    return _make_description(cells, unknown, row)


def _row_numbers(row_numbers: Sequence[int]) -> str:
    return "、".join(str(number) for number in row_numbers)


def _append_row_warnings(
    warnings: list[ReportWarning],
    code: str,
    row_numbers: Sequence[int],
    row_message: str,
) -> None:
    if not row_numbers:
        return
    warnings.append(
        ReportWarning(
            code,
            f"检验表第 {_row_numbers(row_numbers)} 行{row_message}",
        )
    )


def _extract_rows(
    descriptions: Sequence[_DataRow],
    data_rows: Sequence[Sequence[OcrLine]],
    group_labels: set[str],
) -> tuple[tuple[str, ...], tuple[ReportWarning, ...]]:
    warnings: list[ReportWarning] = []
    unknown_rows: list[int] = []
    unparsed_rows: list[int] = []
    output_rows: list[str] = []
    pending_item: str | None = None

    for index, description in enumerate(descriptions):
        row_number = index + 1
        row = data_rows[index]

        if (
            pending_item is not None
            and not description.item
            and description.value
            and not description.unknown
        ):
            description = replace(description, item=pending_item)
            pending_item = None

        if _normalise_label(description.raw) in group_labels:
            output_rows.append(description.raw)
            continue

        if description.unknown:
            output_rows.append(description.raw)
            unknown_rows.append(row_number)
            continue

        is_item_only = bool(
            description.item
            and not (
                description.value
                or description.unit
                or description.flag
                or description.reference
            )
        )
        if is_item_only:
            if _normalise_label(description.item) in group_labels:
                output_rows.append(description.item)
                continue

            if index + 1 < len(descriptions):
                following = descriptions[index + 1]
                if (
                    not following.item
                    and following.value
                    and not following.unknown
                    and _row_is_close(row, data_rows[index + 1])
                ):
                    pending_item = description.item
                    continue

            output_rows.append(description.raw)
            unparsed_rows.append(row_number)
            continue

        if description.item and description.value:
            output_rows.append(
                f"{description.item} "
                f"{_compose_result(description.value, description.unit, description.flag)}"
            )
            continue

        if (
            description.item
            or description.value
            or description.unit
            or description.flag
            or description.reference
        ):
            output_rows.append(description.raw)
            unparsed_rows.append(row_number)

    _append_row_warnings(
        warnings,
        "lab_unknown_column",
        unknown_rows,
        "包含未识别的列，已保留原始行文本。",
    )
    _append_row_warnings(
        warnings,
        "lab_unparsed_row",
        unparsed_rows,
        "字段不完整，已保留原始行文本。",
    )
    return tuple(output_rows), tuple(warnings)


def _extract_geometry(
    lines: Sequence[OcrLine],
    aliases: dict[str, str],
    group_labels: set[str],
) -> LabTableExtraction:
    rows = group_rows(lines)
    if not rows:
        return LabTableExtraction(table_found=False)

    header_index: int | None = None
    header_cells: list[_HeaderCell] = []
    for index, row in enumerate(rows):
        cells = _coalesced_header_cells(row, aliases)
        roles = {cell.role for cell in cells if cell.role is not None}
        if "item" in roles and "result" in roles:
            header_index = index
            header_cells = cells
            break

    if header_index is None:
        return LabTableExtraction(table_found=False)

    role_counts: dict[str, int] = defaultdict(int)
    for cell in header_cells:
        if cell.role is not None:
            role_counts[cell.role] += 1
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

    header_sorted = sorted(header_cells, key=lambda cell: cell.center_x)
    columns: list[_Column] = []
    for index, cell in enumerate(header_sorted):
        columns.append(
            _Column(
                role=cell.role or f"unknown_{index}",
                center_x=cell.center_x,
            )
        )
    centers = [column.center_x for column in columns]
    unknown_roles = {
        column.role for column in columns if column.role.startswith("unknown_")
    }
    data_rows = rows[header_index + 1 :]
    descriptions = [
        _describe_row(row, columns, centers, unknown_roles) for row in data_rows
    ]
    output_rows, warnings = _extract_rows(descriptions, data_rows, group_labels)
    return LabTableExtraction(
        table_found=True,
        rows=output_rows,
        warnings=warnings,
    )


def _grid_row_lines(
    lines: Sequence[OcrLine],
    grid: LabTableGrid,
) -> list[list[OcrLine]]:
    rows: list[list[OcrLine]] = [[] for _ in grid.rows]
    for line in lines:
        row_index = _band_index(line.center_y, grid.rows)
        if row_index is not None:
            rows[row_index].append(line)
    return rows


def _grid_cell_text(
    row: Sequence[OcrLine],
    column: TextBand,
) -> str:
    return _join_cell(
        [line for line in row if column.start <= line.center_x <= column.end]
    )


def _grid_header_data_start(
    row_lines: Sequence[Sequence[OcrLine]],
    grid: LabTableGrid,
    aliases: dict[str, str],
) -> tuple[int, tuple[str, ...]] | None:
    cell_rows = [
        tuple(_grid_cell_text(row, column) for column in grid.columns)
        for row in row_lines
    ]
    anchor: int | None = None
    resolved: list[str | None] = []
    for index, cells in enumerate(cell_rows):
        roles = [
            aliases.get(_normalise_label(text)) if text else None for text in cells
        ]
        if "item" in roles and "result" in roles:
            anchor = index
            resolved = roles
            break
    if anchor is None:
        return None

    used_rows = {anchor}
    for index, role in enumerate(resolved):
        if role is not None:
            continue
        center = cell_rows[anchor][index]
        above = cell_rows[anchor - 1][index] if anchor > 0 else ""
        below = cell_rows[anchor + 1][index] if anchor + 1 < len(cell_rows) else ""
        candidates: list[tuple[str, set[int]]] = []
        if center:
            if above:
                candidates.append((above + center, {anchor - 1, anchor}))
            if below:
                candidates.append((center + below, {anchor, anchor + 1}))
            if above and below:
                candidates.append(
                    (above + center + below, {anchor - 1, anchor, anchor + 1})
                )
        else:
            if above:
                candidates.append((above, {anchor - 1}))
            if below:
                candidates.append((below, {anchor + 1}))
            if above and below:
                candidates.append((above + below, {anchor - 1, anchor + 1}))
        for text, rows_used in candidates:
            candidate_role = aliases.get(_normalise_label(text))
            if candidate_role is not None:
                resolved[index] = candidate_role
                used_rows.update(rows_used)
                break

    if any(role is None for role in resolved):
        return None
    roles = tuple(role for role in resolved if role is not None)
    if len(set(roles)) != len(roles):
        return None
    return max(used_rows) + 1, roles


def _describe_grid_row(
    row: Sequence[OcrLine],
    grid: LabTableGrid,
    roles: Sequence[str],
) -> _DataRow:
    cells: dict[str, list[OcrLine]] = defaultdict(list)
    unknown: list[OcrLine] = []
    for line in row:
        column_index = _band_index(line.center_x, grid.columns)
        if column_index is None:
            unknown.append(line)
            continue
        cells[roles[column_index]].append(line)
    return _make_description(cells, unknown, row)


def _extract_grid(
    lines: Sequence[OcrLine],
    grid: LabTableGrid,
    aliases: dict[str, str],
    group_labels: set[str],
) -> LabTableExtraction | None:
    row_lines = _grid_row_lines(lines, grid)
    header_result = _grid_header_data_start(row_lines, grid, aliases)
    if header_result is None:
        return None
    data_start, roles = header_result
    data_rows = row_lines[data_start:]
    descriptions = [_describe_grid_row(row, grid, roles) for row in data_rows]
    output_rows, warnings = _extract_rows(descriptions, data_rows, group_labels)
    return LabTableExtraction(
        table_found=True,
        rows=output_rows,
        warnings=warnings,
    )


def extract_lab_table(
    lines: Sequence[OcrLine],
    profile: LabColumnProfile,
    *,
    group_headings: Sequence[str] = (),
    image: np.ndarray | None = None,
) -> LabTableExtraction:
    """Extract compact test rows from a laboratory table, or report no table."""
    aliases = _alias_map(profile)
    group_labels = {
        _normalise_label(heading)
        for heading in group_headings
        if _normalise_label(heading)
    }

    grid = detect_table_grid(image)
    if grid is not None:
        extracted = _extract_grid(lines, grid, aliases, group_labels)
        if extracted is not None:
            return extracted

    return _extract_geometry(lines, aliases, group_labels)
