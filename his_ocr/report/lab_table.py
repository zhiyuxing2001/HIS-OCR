"""Convert a detected laboratory table into indicator/result text lines.

Columns are reconstructed from the printed header and optional table-line
geometry. The parser never guesses missing values, units, or flags: unreliable
rows are kept as raw text with warnings, and non-empty rows are never silently
dropped. Side-by-side borderless tables are parsed as separate column blocks.
"""

from __future__ import annotations

import re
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
_ROLE_ORDER = ("item", "name", "result", "unit", "flag", "reference", "ignore")
_LABEL_ROLES = frozenset({"item", "name"})
_VALUE_ROLES = frozenset({"result", "unit", "flag", "reference", "ignore"})
_ARROW_RE = re.compile(r"[↑↓]+")
_REFERENCE_SUFFIX_RE = re.compile(
    r"(?P<reference>"
    r"(?:\d+(?:\.\d+)?\s*[-–—~]\s*\d+(?:\.\d+)?)"
    r"|(?:[<>≤≥]=?\s*\d+(?:\.\d+)?)"
    r")$"
)
_HEADER_FRAGMENT_GAP_RATIO = 1.0
_ROW_CONTINUATION_GAP_RATIO = 1.5
_SPAN_TOLERANCE_RATIO = 0.5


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
    name: str
    value: str
    unit: str
    flag: str
    reference: str
    unknown: tuple[OcrLine, ...]
    spanning: tuple[OcrLine, ...]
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


def _header_block_is_valid(cells: Sequence[_HeaderCell]) -> bool:
    roles = [cell.role for cell in cells if cell.role is not None]
    return (
        "result" in roles
        and any(role in _LABEL_ROLES for role in roles)
        and len(roles) == len(set(roles))
    )


def _split_header_blocks(cells: Sequence[_HeaderCell]) -> list[list[_HeaderCell]]:
    blocks: list[list[_HeaderCell]] = []
    current: list[_HeaderCell] = []
    for cell in sorted(cells, key=lambda item: item.center_x):
        if current:
            roles = {item.role for item in current if item.role is not None}
            if "result" in roles and (
                cell.role in _LABEL_ROLES
                or (cell.role is not None and cell.role in roles)
            ):
                blocks.append(current)
                current = []
        current.append(cell)
    if current:
        blocks.append(current)
    return blocks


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


def _extract_arrows(value: str, unit: str, flag: str) -> tuple[str, str, str]:
    found: list[str] = []

    def clean(text: str) -> str:
        arrows = "".join(_ARROW_RE.findall(text))
        if arrows:
            found.append(arrows)
        return normalize_text(_ARROW_RE.sub(" ", text))

    cleaned_value = clean(value)
    cleaned_unit = clean(unit)
    cleaned_flag = clean(flag)
    flags = "".join(part for part in (cleaned_flag, *found) if part)
    return cleaned_value, cleaned_unit, flags


def _is_arrow_only(text: str) -> bool:
    stripped = normalize_text(text)
    return bool(stripped) and all(character in "↑↓" for character in stripped)


def _split_merged_reference(text: str) -> tuple[str, str] | None:
    normalized = normalize_text(text)
    match = _REFERENCE_SUFFIX_RE.search(normalized)
    if match is None:
        return None
    prefix = normalized[: match.start()].strip()
    reference = match.group("reference").strip()
    if not prefix or not reference:
        return None
    return prefix, reference


def _line_with_text(line: OcrLine, text: str) -> OcrLine:
    return OcrLine(
        text=text,
        confidence=line.confidence,
        points=line.points,
    )


def _split_spanning_unit_value(
    line: OcrLine,
    role: str,
    boundaries: Sequence[float],
    role_indices: Mapping[str, int],
    tolerance: float,
    cells: dict[str, list[OcrLine]],
) -> bool:
    if role not in {"unit", "reference"}:
        return False
    unit_index = role_indices.get("unit")
    reference_index = role_indices.get("reference")
    if (
        unit_index is None
        or reference_index is None
        or reference_index != unit_index + 1
    ):
        return False
    unit_left = boundaries[unit_index - 1] if unit_index > 0 else float("-inf")
    if line.left < unit_left - tolerance:
        return False
    split = _split_merged_reference(line.text)
    if split is None:
        return False
    prefix, reference = split
    cells["unit"].append(_line_with_text(line, prefix))
    cells["reference"].append(_line_with_text(line, reference))
    return True


def _make_description(
    cells: Mapping[str, Sequence[OcrLine]],
    unknown_lines: Sequence[OcrLine],
    spanning_lines: Sequence[OcrLine],
    row_lines: Sequence[OcrLine],
) -> _DataRow:
    value, unit, flag = _extract_arrows(
        _join_cell(cells.get("result", ())),
        _join_cell(cells.get("unit", ())),
        _join_cell(cells.get("flag", ())),
    )
    return _DataRow(
        item=_join_cell(cells.get("item", ())),
        name=_join_cell(cells.get("name", ())),
        value=value,
        unit=unit,
        flag=flag,
        reference=_join_cell(cells.get("reference", ())),
        unknown=tuple(unknown_lines),
        spanning=tuple(spanning_lines),
        raw=join_row_text(row_lines),
    )


def _describe_row(
    row: Sequence[OcrLine],
    columns: Sequence[_Column],
    centers: Sequence[float],
    unknown_roles: set[str],
) -> _DataRow:
    cells: dict[str, list[OcrLine]] = defaultdict(list)
    spanning: list[OcrLine] = []
    boundaries = [(left + right) / 2.0 for left, right in pairwise(centers)]
    roles = [column.role for column in columns]
    role_indices = {role: index for index, role in enumerate(roles)}
    for line in row:
        column_index = _column_for_x(line.center_x, centers)
        column = columns[column_index]
        tolerance = line.height * _SPAN_TOLERANCE_RATIO
        lower = boundaries[column_index - 1] if column_index > 0 else float("-inf")
        upper = (
            boundaries[column_index] if column_index < len(boundaries) else float("inf")
        )
        columns_span = line.left < lower - tolerance or line.right > upper + tolerance
        if columns_span and not _is_arrow_only(line.text):
            if _split_spanning_unit_value(
                line,
                column.role,
                boundaries,
                role_indices,
                tolerance,
                cells,
            ):
                continue
            if column.role in _VALUE_ROLES:
                spanning.append(line)
        cells[column.role].append(line)
    unknown = tuple(line for role in unknown_roles for line in cells.get(role, ()))
    return _make_description(cells, unknown, spanning, row)


def _row_numbers(row_numbers: Sequence[int]) -> str:
    return "、".join(str(number) for number in row_numbers)


def _append_row_warnings(
    warnings: list[ReportWarning],
    code: str,
    row_numbers: Sequence[int],
    row_message: str,
    table_label: str,
) -> None:
    if not row_numbers:
        return
    warnings.append(
        ReportWarning(
            code,
            f"{table_label}第 {_row_numbers(row_numbers)} 行{row_message}",
        )
    )


def _extract_rows(
    descriptions: Sequence[_DataRow],
    data_rows: Sequence[Sequence[OcrLine]],
    group_labels: set[str],
    table_label: str,
) -> tuple[tuple[str, ...], tuple[ReportWarning, ...]]:
    warnings: list[ReportWarning] = []
    unknown_rows: list[int] = []
    spanning_rows: list[int] = []
    unparsed_rows: list[int] = []
    output_rows: list[str] = []
    pending_label: tuple[str, str] | None = None

    for index, description in enumerate(descriptions):
        row_number = index + 1
        row = data_rows[index]

        if (
            pending_label is not None
            and not description.item
            and not description.name
            and description.value
            and not description.unknown
            and not description.spanning
        ):
            description = replace(
                description,
                item=pending_label[0],
                name=pending_label[1],
            )
            pending_label = None

        if _normalise_label(description.raw) in group_labels:
            output_rows.append(description.raw)
            continue

        if description.unknown:
            output_rows.append(description.raw)
            unknown_rows.append(row_number)
            continue

        if description.spanning:
            output_rows.append(description.raw)
            spanning_rows.append(row_number)
            continue

        has_label = bool(description.item or description.name)
        is_label_only = bool(
            has_label
            and not (
                description.value
                or description.unit
                or description.flag
                or description.reference
            )
        )
        if is_label_only:
            label = " ".join(
                part for part in (description.item, description.name) if part
            )
            if (
                _normalise_label(description.item) in group_labels
                or _normalise_label(description.name) in group_labels
            ):
                output_rows.append(label)
                continue

            if index + 1 < len(descriptions):
                following = descriptions[index + 1]
                if (
                    not following.item
                    and not following.name
                    and following.value
                    and not following.unknown
                    and not following.spanning
                    and _row_is_close(row, data_rows[index + 1])
                ):
                    pending_label = (description.item, description.name)
                    continue

            output_rows.append(description.raw)
            unparsed_rows.append(row_number)
            continue

        if has_label and description.value:
            label = " ".join(
                part for part in (description.item, description.name) if part
            )
            output_rows.append(
                f"{label} "
                f"{_compose_result(description.value, description.unit, description.flag)}"
            )
            continue

        if (
            has_label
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
        table_label,
    )
    _append_row_warnings(
        warnings,
        "lab_spanning_row",
        spanning_rows,
        "存在跨列识别的文本，已保留原始行文本。",
        table_label,
    )
    _append_row_warnings(
        warnings,
        "lab_unparsed_row",
        unparsed_rows,
        "字段不完整，已保留原始行文本。",
        table_label,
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

    header_row: list[OcrLine] | None = None
    header_blocks: list[list[_HeaderCell]] = []
    header_index: int | None = None
    for index, row in enumerate(rows):
        cells = _coalesced_header_cells(row, aliases)
        roles = {cell.role for cell in cells if cell.role is not None}
        if "result" not in roles or not (_LABEL_ROLES & roles):
            continue
        blocks = _split_header_blocks(cells)
        if not all(_header_block_is_valid(block) for block in blocks):
            return LabTableExtraction(
                table_found=False,
                warnings=(
                    ReportWarning(
                        "lab_ambiguous_columns",
                        "检验表存在重复的列标题，已按通用文本输出。",
                    ),
                ),
            )
        header_row = row
        header_blocks = blocks
        header_index = index
        break

    if header_row is None or header_index is None:
        return LabTableExtraction(table_found=False)

    header_blocks.sort(key=lambda block: min(cell.center_x for cell in block))
    boundaries = [
        (max(cell.center_x for cell in left) + min(cell.center_x for cell in right))
        / 2.0
        for left, right in pairwise(header_blocks)
    ]
    header_floor = max(line.bottom for line in header_row)
    remaining_lines = [line for line in lines if line.center_y > header_floor]

    output_rows: list[str] = []
    warnings: list[ReportWarning] = []
    multiple_blocks = len(header_blocks) > 1
    for block_index, block in enumerate(header_blocks):
        block_lines = [
            line
            for line in remaining_lines
            if bisect_right(boundaries, line.center_x) == block_index
        ]
        block_rows = group_rows(block_lines)
        columns = [
            _Column(
                role=cell.role or f"unknown_{index}",
                center_x=cell.center_x,
            )
            for index, cell in enumerate(block)
        ]
        centers = [column.center_x for column in columns]
        unknown_roles = {
            column.role for column in columns if column.role.startswith("unknown_")
        }
        descriptions = [
            _describe_row(row, columns, centers, unknown_roles) for row in block_rows
        ]
        table_label = (
            f"检验表（第 {block_index + 1} 列）" if multiple_blocks else "检验表"
        )
        block_output, block_warnings = _extract_rows(
            descriptions,
            block_rows,
            group_labels,
            table_label,
        )
        output_rows.extend(block_output)
        warnings.extend(block_warnings)

    return LabTableExtraction(
        table_found=True,
        rows=tuple(output_rows),
        warnings=tuple(warnings),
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
        if "result" in roles and any(role in _LABEL_ROLES for role in roles):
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
    return _make_description(cells, unknown, (), row)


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
    output_rows, warnings = _extract_rows(
        descriptions,
        data_rows,
        group_labels,
        "检验表",
    )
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
