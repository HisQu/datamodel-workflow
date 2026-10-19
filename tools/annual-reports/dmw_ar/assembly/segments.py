"""A document's segments: the pre-split tree, and the tree the fallback configuration cuts.

**Pre-split** (ingestion IN-5, Q-31), content D-4's form `{type, ordinal, start, end,
children}` in Unicode code points:

    section                    the whole text
      heading                  the title, without `#` (leading child, no ordinal)
      subsection.N             a heading to the next heading of its level or above
        heading
        subsection.N …         at most `MAXIMUM_SUBSECTION_DEPTH` deep
        paragraph.N · footnote.N · aside.N
        list.N → item.N
        table.N → caption (leading), header.N, row.N

Ordinals count per type among siblings, from 1.

**Fallback** (`SEGMENTATION`, for a server without pre-split import): `section` → leading
`heading` (the first block, `#` included) and `block.N`; a block's lines that start with
`| ` are `row.N`. The dry run checks that the server's segmenter cuts exactly this.

Pure.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw_ar.layout.blocks import BlockKind

if TYPE_CHECKING:
    from dmw_ar.assembly.text_layout import LaidOutText, PlacedBlock
    from dmw_ar.output import JsonValue

MAXIMUM_SUBSECTION_DEPTH: Final = 4
ROW_START: Final = "| "

SEGMENTATION: Final = {
    "document_segment_type": "section",
    "format": "dmw-segmentation/1",
    "rules": {
        "block": {
            "boundary_pattern": "(?m)^(?P<start>\\| )",
            "leading_segment_type": None,
            "repeated_segment_type": "row",
            "trim_whitespace": True,
        },
        "section": {
            "boundary_pattern": "\\n\\n(?P<start>[^\\n])",
            "leading_segment_type": "heading",
            "repeated_segment_type": "block",
            "trim_whitespace": True,
        },
    },
}
"""The fallback `dmw-segmentation/1` configuration of the corpus (ingestion IN-5)."""

_LEAF_TYPE_OF: Final = {
    BlockKind.PARAGRAPH: "paragraph",
    BlockKind.FOOTNOTE: "footnote",
    BlockKind.ASIDE: "aside",
}


@dataclass(slots=True)
class SegmentNode:
    segment_type: str
    ordinal: int | None
    start: int
    end: int
    children: list[SegmentNode] = field(default_factory=list)
    _counts: Counter[str] = field(default_factory=Counter)

    def add(self, segment_type: str, start: int, end: int, *, leading: bool = False) -> SegmentNode:
        ordinal = None
        if not leading:
            self._counts[segment_type] += 1
            ordinal = self._counts[segment_type]
        child = SegmentNode(segment_type, ordinal, start, end)
        self.children.append(child)
        return child

    def as_json_value(self) -> dict[str, JsonValue]:
        return {
            "children": [child.as_json_value() for child in self.children],
            "end": self.end,
            "ordinal": self.ordinal,
            "start": self.start,
            "type": self.segment_type,
        }

    def walk(self, prefix: str = "") -> list[tuple[str, SegmentNode]]:
        """Every segment below this one with its path, parents first."""
        found: list[tuple[str, SegmentNode]] = []
        for child in self.children:
            name = (
                child.segment_type
                if child.ordinal is None
                else f"{child.segment_type}.{child.ordinal}"
            )
            path = f"{prefix}/{name}" if prefix else name
            found.append((path, child))
            found.extend(child.walk(path))
        return found


@dataclass(frozen=True, slots=True)
class DocumentSegments:
    pre_split: SegmentNode
    fallback: SegmentNode
    table_paths: tuple[tuple[PlacedBlock, str], ...]
    """Each table block with its pre-split path, for the `tables/` output."""


def document_segments(laid_out: LaidOutText) -> DocumentSegments:
    blocks = laid_out.blocks
    length = len(laid_out.text)
    pre_split = SegmentNode("section", None, 0, length)
    fallback = SegmentNode("section", None, 0, length)
    title = blocks[0]
    pre_split.add("heading", title.lines[0].start, title.lines[-1].end, leading=True)
    fallback.add("heading", title.start, title.end, leading=True)
    open_sections: list[tuple[int, SegmentNode]] = []
    table_nodes: list[tuple[PlacedBlock, SegmentNode]] = []
    for placed in blocks[1:]:
        block_node = fallback.add("block", placed.start, placed.end)
        for line in placed.lines:
            if laid_out.text.startswith(ROW_START, line.start):
                block_node.add("row", line.start, line.end)
        if placed.relative_level is not None:
            depth = min(placed.relative_level - 1, MAXIMUM_SUBSECTION_DEPTH)
            while open_sections and open_sections[-1][0] >= depth:
                open_sections.pop()
            for _, open_section in open_sections:
                open_section.end = placed.end
            parent = open_sections[-1][1] if open_sections else pre_split
            section = parent.add("subsection", placed.start, placed.end)
            section.add("heading", placed.lines[0].start, placed.lines[-1].end, leading=True)
            open_sections.append((depth, section))
            continue
        parent = open_sections[-1][1] if open_sections else pre_split
        for _, section in open_sections:
            section.end = placed.end
        node = _content_node(parent, placed)
        if placed.block.kind is BlockKind.TABLE:
            table_nodes.append((placed, node))
    paths = {id(node): path for path, node in pre_split.walk()}
    return DocumentSegments(
        pre_split=pre_split,
        fallback=fallback,
        table_paths=tuple((placed, paths[id(node)]) for placed, node in table_nodes),
    )


def _content_node(parent: SegmentNode, placed: PlacedBlock) -> SegmentNode:
    block = placed.block
    if block.kind is BlockKind.LIST:
        node = parent.add("list", placed.start, placed.end)
        for line in placed.lines:
            node.add("item", line.start, line.end)
        return node
    if block.kind is BlockKind.TABLE:
        node = parent.add("table", placed.start, placed.end)
        rows = placed.lines
        if block.caption:
            node.add("caption", rows[0].start, rows[0].end, leading=True)
            rows = rows[1:]
        for index, line in enumerate(rows):
            node.add("header" if index < block.header_rows else "row", line.start, line.end)
        return node
    return parent.add(_LEAF_TYPE_OF.get(block.kind, "paragraph"), placed.start, placed.end)
