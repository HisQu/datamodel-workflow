"""The report's outline as a tree with stable paths. Pure.

The path of a node is its 1-based position among its siblings, joined with dots from the
top (`3.2` is the second child of the third top-level bookmark). A bookmark deeper than
its predecessor by more than one level hangs below the nearest shallower one, so depth
in the tree, not the PDF's level number, counts. The same PDF always gives the same paths,
so re-imports find their documents again (ingestion IN-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw_ar.layout.text import normalise

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_ar.reading.model import OutlineEntry


@dataclass(frozen=True, slots=True)
class OutlineNode:
    order: int
    """The bookmark's position in the outline, as `OutlineEntry.order`."""
    depth: int
    """1 for top-level bookmarks."""
    path: str
    title: str
    """Normalised, on one line."""
    parent: int | None
    """The parent's `order`."""
    page_number: int | None


@dataclass(frozen=True, slots=True)
class OutlineTree:
    nodes: tuple[OutlineNode, ...]
    """In outline order."""

    def node(self, order: int) -> OutlineNode:
        return self.nodes[order]

    def ancestors(self, order: int) -> list[OutlineNode]:
        """The node itself, then its parent, up to its top-level ancestor."""
        chain = [self.nodes[order]]
        while chain[-1].parent is not None:
            chain.append(self.nodes[chain[-1].parent])
        return chain

    def children(self, order: int) -> list[OutlineNode]:
        return [node for node in self.nodes if node.parent == order]

    def has_children(self, order: int) -> bool:
        return any(node.parent == order for node in self.nodes)


def build_outline_tree(entries: Sequence[OutlineEntry]) -> OutlineTree:
    nodes: list[OutlineNode] = []
    open_nodes: list[tuple[int, OutlineNode]] = []
    """(PDF level, node) from the top down to the last node."""
    child_counts: dict[int | None, int] = {}
    for position, entry in enumerate(entries):
        while open_nodes and open_nodes[-1][0] >= entry.level:
            open_nodes.pop()
        parent = open_nodes[-1][1] if open_nodes else None
        parent_order = None if parent is None else parent.order
        child_counts[parent_order] = child_counts.get(parent_order, 0) + 1
        ordinal = child_counts[parent_order]
        node = OutlineNode(
            order=position,
            depth=1 if parent is None else parent.depth + 1,
            path=str(ordinal) if parent is None else f"{parent.path}.{ordinal}",
            title=" ".join(normalise(entry.title).split()),
            parent=parent_order,
            page_number=entry.page_number,
        )
        nodes.append(node)
        open_nodes.append((entry.level, node))
    return OutlineTree(tuple(nodes))
