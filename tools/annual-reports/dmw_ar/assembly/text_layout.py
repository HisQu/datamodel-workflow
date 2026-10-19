"""A document's blocks as its text, with the span of every block and line (ingestion IN-4).

    # Grundlagen des Konzerns            the document's title: `#`
    ## Immaterielle Ressourcen          deeper headings: `##` … `######`
    Unsere Marken, Patente …            a paragraph, footnote or aside: one line
    Entwicklung der … (in Mio. €)        a table: its caption line, then
    | | Geschäfts- oder Firmenwert |     one line per row, header rows first
    • Schutzrechte und Lizenzen          a list: one line per item

Blocks are separated by one empty line, lines inside a block by a line break; no trailing
newline. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw_ar.layout.blocks import BlockKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_ar.layout.blocks import Block

BLOCK_SEPARATOR: Final = "\n\n"
LINE_SEPARATOR: Final = "\n"
HEADING_MARK: Final = "#"
DOCUMENT_TITLE_LEVEL: Final = 1
DEEPEST_HEADING_LEVEL: Final = 6


@dataclass(frozen=True, slots=True)
class PlacedLine:
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class PlacedBlock:
    block: Block
    start: int
    end: int
    lines: tuple[PlacedLine, ...]
    """For a heading, its title without the `#` marker."""
    relative_level: int | None
    """For headings: 1 for the document's title, 2 to 6 below it."""


@dataclass(frozen=True, slots=True)
class LaidOutText:
    text: str
    blocks: tuple[PlacedBlock, ...]


def lay_out_text(blocks: Sequence[Block], title_level: int) -> LaidOutText:
    """`blocks` start with the document's title heading, whose report level is
    `title_level`; deeper headings are written relative to it."""
    parts: list[str] = []
    placed: list[PlacedBlock] = []
    position = 0
    for index, block in enumerate(blocks):
        if index:
            parts.append(BLOCK_SEPARATOR)
            position += len(BLOCK_SEPARATOR)
        level = None
        prefix = ""
        if block.kind is BlockKind.HEADING:
            level = (
                DOCUMENT_TITLE_LEVEL
                if index == 0
                else min(
                    max((block.heading_level or title_level) - title_level + 1, 2),
                    DEEPEST_HEADING_LEVEL,
                )
            )
            prefix = HEADING_MARK * level + " "
        start = position
        position += len(prefix)
        lines: list[PlacedLine] = []
        for line_index, line in enumerate(block.lines):
            if line_index:
                position += len(LINE_SEPARATOR)
            lines.append(PlacedLine(position, position + len(line.text)))
            position += len(line.text)
        parts.append(prefix + LINE_SEPARATOR.join(line.text for line in block.lines))
        placed.append(PlacedBlock(block, start, position, tuple(lines), level))
    return LaidOutText("".join(parts), tuple(placed))
