"""Assemble a report's pages into blocks in reading order. Pure.

Blocks (ingestion IN-4): headings, paragraphs, lists, tables, footnotes and asides. On each
page, headings, tables and the remaining lines are taken in reading order. Lines form
paragraphs: a new paragraph starts at a gap wider than the style's paragraph gap
(`styles.py`), at a change of font size or between main text and aside, at a bullet, and
at a dash (en dash and space), number or letter item in a list or after a finished
sentence. A paragraph that ends a column or page without ending its sentence continues in
the next column or page if that starts with a lower-case line of the same size, so text
broken by a column or page break is one block, with both pages.

Consecutive item paragraphs (starting with a bullet, a dash, `1.` or `a)`) form one list,
one line per item. A small-print paragraph low on the page that starts with a marker (`1`,
`a`, `*`) is a footnote. A paragraph of one short line just above a table is its caption.

Every line of a block records at which offset each page's text starts, so every segment
can name its pages.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw_ar.layout.headings import Heading
from dmw_ar.layout.text import SOFT_HYPHEN, ends_sentence, join_lines, line_text, normalise

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw_ar.layout.headings import HeadingSource
    from dmw_ar.layout.styles import StyleStatistics
    from dmw_ar.layout.tables import DetectedTable
    from dmw_ar.reading.model import PageContent, PageLine

_STRONG_BULLETS: Final = frozenset("•▪■●○◦‣►✓➢➤")
_LIST_MARKER: Final = re.compile(
    r"^(?:[\u2022\u25aa\u25a0\u25cf\u25cb\u25e6\u2023\u25ba\u2713\u27a2\u27a4]"
    r"|[\u2013\u2014-] |\(?\d{1,2}[.)] |\(?[a-z]\) )"
)
_FOOTNOTE_MARKER: Final = re.compile(r"^(?:\d{1,2}|[a-z]|\*{1,3}|[¹²³⁴⁵⁶⁷⁸⁹⁰]{1,2})(?:\)|\s)")
_SIZE_CHANGE_TENTHS: Final = 5
_FOOTNOTE_SMALLER_TENTHS: Final = 10
_FOOTNOTE_TOP_FRACTION: Final = 0.6
_CAPTION_GAP_IN_LINE_HEIGHTS: Final = 1.5
_CAPTION_MAXIMUM_CHARACTERS: Final = 160
CELL_SEPARATOR: Final = "|"
CELL_SEPARATOR_IN_CELL: Final = "¦"


class BlockKind(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST = "list"
    TABLE = "table"
    FOOTNOTE = "footnote"
    ASIDE = "aside"


@dataclass(frozen=True, slots=True)
class PageStart:
    offset: int
    """Offset in the line's text where this page's text starts."""
    page_number: int


@dataclass(frozen=True, slots=True)
class BlockLine:
    text: str
    """Normalised, without line breaks or surrounding whitespace."""
    page_starts: tuple[PageStart, ...]


@dataclass(frozen=True, slots=True)
class Block:
    kind: BlockKind
    lines: tuple[BlockLine, ...]
    """One for headings, paragraphs, footnotes and asides; one per item for lists; the
    caption (if any) and one per row for tables, as `| cell | cell |`."""
    heading_level: int | None = None
    """For headings: the level in the whole report's outline (1 for parts)."""
    heading_source: HeadingSource | None = None
    outline_orders: tuple[int, ...] = ()
    """For headings: the bookmarks they stand for."""
    caption: bool = False
    """For tables: whether the first line is the caption."""
    header_rows: int = 0
    table: DetectedTable | None = None

    @property
    def first_page(self) -> int:
        return self.lines[0].page_starts[0].page_number

    @property
    def last_page(self) -> int:
        return self.lines[-1].page_starts[-1].page_number


@dataclass(frozen=True, slots=True)
class AssembledBlocks:
    blocks: tuple[Block, ...]
    dehyphenated_line_breaks: int
    pipes_in_cells: int


def assemble_blocks(
    pages: Sequence[PageContent],
    tables_by_page: Mapping[int, Sequence[DetectedTable]],
    headings_by_page: Mapping[int, Sequence[Heading]],
    statistics: StyleStatistics,
    hyphenation_keep_before: frozenset[str],
) -> AssembledBlocks:
    assembler = _Assembler(statistics, hyphenation_keep_before)
    for page in pages:
        assembler.add_page(
            page,
            tables_by_page.get(page.page_number, ()),
            headings_by_page.get(page.page_number, ()),
        )
    assembler.close_paragraph()
    assembler.close_list()
    return AssembledBlocks(
        blocks=tuple(assembler.blocks),
        dehyphenated_line_breaks=assembler.dehyphenated_line_breaks,
        pipes_in_cells=assembler.pipes_in_cells,
    )


@dataclass(slots=True)
class _OpenParagraph:
    text: str
    first_line: PageLine
    last_line: PageLine
    page_height: float
    line_count: int = 1
    page_starts: list[PageStart] = field(default_factory=list)


type _PageItem = Heading | DetectedTable | int
"""A heading, a table, or the index of a line that belongs to neither."""


class _Assembler:
    def __init__(self, statistics: StyleStatistics, keep_before: frozenset[str]) -> None:
        self._statistics = statistics
        self._keep_before = keep_before
        self._paragraph: _OpenParagraph | None = None
        self._list_items: list[BlockLine] = []
        self.blocks: list[Block] = []
        self.dehyphenated_line_breaks = 0
        self.pipes_in_cells = 0

    def add_page(
        self, page: PageContent, tables: Sequence[DetectedTable], headings: Sequence[Heading]
    ) -> None:
        first_item = True
        for item in _page_items(page, tables, headings):
            if isinstance(item, int):
                self._add_line(page.lines[item], page.height, first_on_page=first_item)
            elif isinstance(item, Heading):
                self.close_paragraph()
                self.close_list()
                self.blocks.append(_heading_block(item))
            else:
                caption = self._take_caption(page.lines[item.first_line_index])
                self.close_paragraph()
                self.close_list()
                self.blocks.append(self._table_block(item, caption))
            first_item = False

    def close_paragraph(self) -> None:
        paragraph = self._paragraph
        self._paragraph = None
        if paragraph is None:
            return
        # Only a soft hyphen at the very end can be left; dropping it moves no offset.
        text = paragraph.text.removesuffix(SOFT_HYPHEN).rstrip()
        if not text:
            return
        line = BlockLine(text, tuple(paragraph.page_starts))
        if paragraph.first_line.aside:
            self._append(Block(BlockKind.ASIDE, (line,)))
        elif self._is_footnote(paragraph, text):
            self._append(Block(BlockKind.FOOTNOTE, (line,)))
        elif _LIST_MARKER.match(text):
            self._list_items.append(line)
        else:
            self._append(Block(BlockKind.PARAGRAPH, (line,)))

    def close_list(self) -> None:
        if self._list_items:
            self.blocks.append(Block(BlockKind.LIST, tuple(self._list_items)))
            self._list_items = []

    def _append(self, block: Block) -> None:
        self.close_list()
        self.blocks.append(block)

    def _add_line(self, line: PageLine, page_height: float, *, first_on_page: bool) -> None:
        text = line_text(line.text)
        paragraph = self._paragraph
        if paragraph is not None and self._continues(
            paragraph, line, text, first_on_page=first_on_page
        ):
            joined = join_lines(paragraph.text, text, self._keep_before)
            self.dehyphenated_line_breaks += joined.dehyphenated
            if line.page_number != paragraph.last_line.page_number:
                paragraph.page_starts.append(PageStart(joined.following_start, line.page_number))
            paragraph.text = joined.text
            paragraph.last_line = line
            paragraph.line_count += 1
            return
        self.close_paragraph()
        self._paragraph = _OpenParagraph(
            text, line, line, page_height, page_starts=[PageStart(0, line.page_number)]
        )

    def _continues(
        self, paragraph: _OpenParagraph, line: PageLine, text: str, *, first_on_page: bool
    ) -> bool:
        previous = paragraph.last_line
        if not text or line.aside != previous.aside:
            return False
        if abs(line.style.size_tenths - previous.style.size_tenths) >= _SIZE_CHANGE_TENTHS:
            return False
        if first_on_page or line.top < previous.top:
            # The next page or column: only an unfinished sentence goes on.
            return (
                (
                    (first_on_page and line.page_number == previous.page_number + 1)
                    or (not first_on_page and line.page_number == previous.page_number)
                )
                and not ends_sentence(paragraph.text)
                and text[0].islower()
            )
        if line.top - previous.bottom >= self._statistics.paragraph_break_gap(previous.style):
            return False
        return not self._starts_item(text, line, paragraph)

    def _starts_item(self, text: str, line: PageLine, paragraph: _OpenParagraph) -> bool:
        if text[0] in _STRONG_BULLETS:
            return True
        if self._is_small(line) and _FOOTNOTE_MARKER.match(text):
            return True
        if _LIST_MARKER.match(text):
            return bool(_LIST_MARKER.match(paragraph.text)) or paragraph.text.rstrip()[-1:] in (
                ".:;!?"
            )
        return False

    def _is_footnote(self, paragraph: _OpenParagraph, text: str) -> bool:
        return (
            self._is_small(paragraph.first_line)
            and paragraph.first_line.top >= _FOOTNOTE_TOP_FRACTION * paragraph.page_height
            and bool(_FOOTNOTE_MARKER.match(text))
        )

    def _is_small(self, line: PageLine) -> bool:
        body = self._statistics.body_style
        return body is not None and (
            line.style.size_tenths <= body.size_tenths - _FOOTNOTE_SMALLER_TENTHS
        )

    def _take_caption(self, first_table_line: PageLine) -> BlockLine | None:
        paragraph = self._paragraph
        if paragraph is None or paragraph.line_count != 1 or paragraph.first_line.aside:
            return None
        last = paragraph.last_line
        gap = first_table_line.top - last.bottom
        text = paragraph.text.rstrip()
        if not (
            -1.0 <= gap <= _CAPTION_GAP_IN_LINE_HEIGHTS * last.height
            and 0 < len(text) < _CAPTION_MAXIMUM_CHARACTERS
            and not _LIST_MARKER.match(text)
        ):
            return None
        self._paragraph = None
        return BlockLine(text, (PageStart(0, last.page_number),))

    def _table_block(self, table: DetectedTable, caption: BlockLine | None) -> Block:
        lines = [] if caption is None else [caption]
        for row in table.rows:
            cells = []
            for cell in row:
                text = normalise(cell)
                self.pipes_in_cells += text.count(CELL_SEPARATOR)
                cells.append(text.replace(CELL_SEPARATOR, CELL_SEPARATOR_IN_CELL))
            row_text = (
                f"{CELL_SEPARATOR} " + f" {CELL_SEPARATOR} ".join(cells) + f" {CELL_SEPARATOR}"
            )
            lines.append(BlockLine(row_text, (PageStart(0, table.page_number),)))
        return Block(
            BlockKind.TABLE,
            tuple(lines),
            caption=caption is not None,
            header_rows=table.header_rows,
            table=table,
        )


def _page_items(
    page: PageContent, tables: Sequence[DetectedTable], headings: Sequence[Heading]
) -> list[_PageItem]:
    """The page's headings, tables and other lines in reading order; a heading placed by
    its bookmark's position alone goes before the first main line at or below it."""
    claimed = {index for table in tables for index in table.line_indexes}
    claimed.update(index for heading in headings for index in heading.line_indexes)
    positioned: list[tuple[int, int, int, _PageItem]] = []
    for order, heading in enumerate(headings):
        if heading.line_indexes:
            index = heading.line_indexes[0]
        else:
            index = next(
                (
                    position
                    for position, line in enumerate(page.lines)
                    if not line.aside and line.top >= heading.top - 1.0
                ),
                len(page.lines),
            )
        positioned.append((index, 0, order, heading))
    positioned.extend(
        (table.first_line_index, 1, order, table) for order, table in enumerate(tables)
    )
    positioned.extend(
        (index, 2, index, index) for index in range(len(page.lines)) if index not in claimed
    )
    positioned.sort(key=lambda item: item[:3])
    return [item for *_, item in positioned]


def _heading_block(heading: Heading) -> Block:
    text = " ".join(normalise(heading.text).split())
    return Block(
        BlockKind.HEADING,
        (BlockLine(text, (PageStart(0, heading.page_number),)),),
        heading_level=heading.level,
        heading_source=heading.source,
        outline_orders=heading.outline_orders,
    )
