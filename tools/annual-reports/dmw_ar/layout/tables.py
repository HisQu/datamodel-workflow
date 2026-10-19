"""Find tables from the layout of a page's lines, and lay their cells out in columns. Pure.

Annual reports draw few or no ruling lines, so tables are found from text (pdfplumber's
`find_tables` misses label columns on half-ruled tables; see README.md): a line is
**tabular** if it has at least two cells (see `reading/lines.py`) and a figure after the
first cell, with no more text cells after the first than figures (so a justified prose
line whose stretched gaps split it into many word cells is not a row). A table is a run
of at least `MINIMUM_TABULAR_ROWS` tabular lines, close together in reading order, with
lines of other kinds inside it if a tabular line follows (wrapped labels, captions of
subtotals), and up to `MAXIMUM_HEADER_LINES` multi-cell lines directly above it.

A table of text only (no figures) is a run of at least `MINIMUM_TEXT_TABLE_ROWS`
multi-cell lines whose second cells start at the same position (within
`TEXT_TABLE_ALIGNMENT`), with single-cell lines between them (wrapped cells); justified
prose split at stretched gaps does not line up so.

Columns are the gaps no tabular row's cell crosses: the cells of the tabular rows are
merged where they overlap, and each cell of each row goes into the column it overlaps
most. Two cells in one column are joined with a space (counted as merged cells), so every
row has one cell per column, an empty column an empty cell. Leading rows whose cells are
mostly not figures are header rows.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING, Final

from dmw_ar.layout.figures import is_figure

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_ar.reading.model import LineCell, PageContent, PageLine

MINIMUM_TABULAR_ROWS: Final = 2
MAXIMUM_HEADER_LINES: Final = 3
MAXIMUM_ROW_GAP_IN_LINE_HEIGHTS: Final = 2.5
MINIMUM_TEXT_TABLE_ROWS: Final = 3
TEXT_TABLE_ALIGNMENT: Final = 4.0


class LineKind(Enum):
    TABULAR = auto()
    MULTI_CELL = auto()
    SINGLE_CELL = auto()


@dataclass(frozen=True, slots=True)
class DetectedTable:
    page_number: int
    first_line_index: int
    last_line_index: int
    """Inclusive; the table is the page's lines from first to last, in reading order."""
    rows: tuple[tuple[str, ...], ...]
    """One per line; every row has one cell per column, possibly empty."""
    header_rows: int
    bbox: tuple[float, float, float, float]
    """x0, top, x1, bottom in points."""
    merged_cells: int
    """Cells that fell into a column already holding a cell of their row."""

    @property
    def line_indexes(self) -> range:
        return range(self.first_line_index, self.last_line_index + 1)


def find_tables(page: PageContent) -> tuple[DetectedTable, ...]:
    lines = page.lines
    kinds = [classify_line(line) for line in lines]
    tables: list[DetectedTable] = []
    previous_end = -1
    index = 0
    while index < len(lines):
        if kinds[index] is not LineKind.TABULAR:
            index += 1
            continue
        end = _run_end(lines, kinds, index)
        tabular_rows = sum(1 for kind in kinds[index : end + 1] if kind is LineKind.TABULAR)
        if tabular_rows >= MINIMUM_TABULAR_ROWS:
            start = _header_start(lines, kinds, index, previous_end)
            tables.append(_table(page, kinds, start, end))
            previous_end = end
        index = end + 1
    taken = {line for table in tables for line in table.line_indexes}
    tables.extend(_text_tables(page, kinds, taken))
    return tuple(sorted(tables, key=lambda table: table.first_line_index))


def _text_tables(
    page: PageContent, kinds: Sequence[LineKind], taken: set[int]
) -> list[DetectedTable]:
    lines = page.lines
    tables: list[DetectedTable] = []
    index = 0
    while index < len(lines):
        if index in taken or kinds[index] is not LineKind.MULTI_CELL:
            index += 1
            continue
        second_cell = lines[index].cells[1].x0
        end = index
        rows = 1
        candidate = index + 1
        while (
            candidate < len(lines)
            and candidate not in taken
            and _close(lines[candidate - 1], lines[candidate])
        ):
            line = lines[candidate]
            if kinds[candidate] is LineKind.MULTI_CELL:
                if abs(line.cells[1].x0 - second_cell) > TEXT_TABLE_ALIGNMENT:
                    break
                rows += 1
                end = candidate
            elif kinds[candidate] is not LineKind.SINGLE_CELL:
                break
            candidate += 1
        if rows >= MINIMUM_TEXT_TABLE_ROWS:
            tables.append(_table(page, kinds, index, end, text_only=True))
            index = end + 1
        else:
            index += 1
    return tables


def classify_line(line: PageLine) -> LineKind:
    if len(line.cells) < 2:
        return LineKind.SINGLE_CELL
    following = line.cells[1:]
    figures = sum(1 for cell in following if is_figure(cell.text))
    if figures and len(following) - figures <= figures:
        return LineKind.TABULAR
    return LineKind.MULTI_CELL


def _run_end(lines: Sequence[PageLine], kinds: Sequence[LineKind], start: int) -> int:
    end = start
    candidate = start + 1
    while candidate < len(lines) and _close(lines[candidate - 1], lines[candidate]):
        if kinds[candidate] is LineKind.TABULAR:
            end = candidate
        elif not (
            candidate + 1 < len(lines)
            and kinds[candidate + 1] is LineKind.TABULAR
            and _close(lines[candidate], lines[candidate + 1])
        ):
            break
        candidate += 1
    return end


def _header_start(
    lines: Sequence[PageLine], kinds: Sequence[LineKind], start: int, previous_end: int
) -> int:
    header_start = start
    while (
        header_start - 1 > previous_end
        and start - (header_start - 1) <= MAXIMUM_HEADER_LINES
        and kinds[header_start - 1] is LineKind.MULTI_CELL
        and _close(lines[header_start - 1], lines[header_start])
    ):
        header_start -= 1
    return header_start


def _close(upper: PageLine, lower: PageLine) -> bool:
    """Whether `lower` follows `upper` closely below it, in the same kind of column."""
    gap = lower.top - upper.bottom
    return (
        lower.top >= upper.top
        and upper.aside == lower.aside
        and gap <= MAXIMUM_ROW_GAP_IN_LINE_HEIGHTS * max(upper.height, lower.height)
    )


def _table(
    page: PageContent,
    kinds: Sequence[LineKind],
    start: int,
    end: int,
    *,
    text_only: bool = False,
) -> DetectedTable:
    """The table of lines `start` to `end`; its columns come from its tabular lines, or
    for a table of text from its multi-cell lines, which also has no header rows."""
    lines = page.lines
    table_lines = lines[start : end + 1]
    wanted = LineKind.MULTI_CELL if text_only else LineKind.TABULAR
    columns = _columns([lines[index] for index in range(start, end + 1) if kinds[index] is wanted])
    rows: list[tuple[str, ...]] = []
    merged_cells = 0
    for line in table_lines:
        row, merged = _row(line.cells, columns)
        rows.append(row)
        merged_cells += merged
    return DetectedTable(
        page_number=page.page_number,
        first_line_index=start,
        last_line_index=end,
        rows=tuple(rows),
        header_rows=0 if text_only else _header_row_count(rows),
        bbox=(
            min(line.x0 for line in table_lines),
            table_lines[0].top,
            max(line.x1 for line in table_lines),
            table_lines[-1].bottom,
        ),
        merged_cells=merged_cells,
    )


type _Column = tuple[float, float]


def _columns(tabular_lines: Sequence[PageLine]) -> list[_Column]:
    spans = sorted((cell.x0, cell.x1) for line in tabular_lines for cell in line.cells)
    columns: list[_Column] = []
    for x0, x1 in spans:
        if columns and x0 <= columns[-1][1]:
            columns[-1] = (columns[-1][0], max(columns[-1][1], x1))
        else:
            columns.append((x0, x1))
    return columns


def _row(cells: Sequence[LineCell], columns: Sequence[_Column]) -> tuple[tuple[str, ...], int]:
    texts: list[list[str]] = [[] for _ in columns]
    for cell in cells:
        texts[_column_of(cell, columns)].append(cell.text)
    merged = sum(len(parts) - 1 for parts in texts if len(parts) > 1)
    return tuple(" ".join(parts) for parts in texts), merged


def _column_of(cell: LineCell, columns: Sequence[_Column]) -> int:
    overlaps = [min(cell.x1, x1) - max(cell.x0, x0) for x0, x1 in columns]
    best = max(range(len(columns)), key=lambda index: (overlaps[index], -index))
    if overlaps[best] > 0:
        return best
    centre = (cell.x0 + cell.x1) / 2
    return min(
        range(len(columns)),
        key=lambda index: (abs((columns[index][0] + columns[index][1]) / 2 - centre), index),
    )


def _header_row_count(rows: Sequence[tuple[str, ...]]) -> int:
    """Leading rows whose filled cells are mostly not figures; years (`2024`, `2025`) count
    as header text, as column headers are often years. The last row is never a header."""
    count = 0
    for row in rows[:-1]:
        filled = [cell for cell in row if cell]
        figures = sum(1 for cell in filled if is_figure(cell) and not _is_year(cell))
        if not filled or 2 * figures > len(filled):
            break
        count += 1
    return count


def _is_year(text: str) -> bool:
    return len(text) == 4 and text.isdigit() and text.startswith(("19", "20"))
