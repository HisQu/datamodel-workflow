"""Which blocks make which document (ingestion IN-3). Pure.

Every block belongs to the bookmark whose heading came last before it in reading order (a
heading that several bookmarks share belongs to the deepest). Then:

- **Chapter:** a node at `document_outline_level` with everything under it is one
  document, path `3.2`. So is a shallower node without children (`4`).
- **Part intro:** the text of a shallower node before its first child is a document of its
  own, path `3.0`, if it holds more than its heading.
- **Front matter:** text before the first bookmark is document `0`, under the report title.
- **Size guard:** a document longer than `maximum_document_characters` is split at its
  next outline level: its own text becomes `3.2.0`, each child a document. Repeated as
  needed; a document with no level left to split at stays whole and is reported.
- **Exclusions:** a node whose title, or an ancestor's, matches `exclude_sections` is left
  out with everything under it (chapters about named persons, IN-8).

A document always starts with its title heading; if the PDF gave none (a bookmark not
found), the bookmark's title is used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw_ar.assembly.text_layout import lay_out_text
from dmw_ar.layout.blocks import Block, BlockKind, BlockLine, PageStart
from dmw_ar.layout.headings import HeadingSource

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_ar.assembly.outline_tree import OutlineNode, OutlineTree
    from dmw_ar.reports import ReportSource

FRONT_MATTER_PATH: Final = "0"
INTRO_SUFFIX: Final = ".0"


@dataclass(frozen=True, slots=True)
class PlannedDocument:
    outline_path: str
    node: OutlineNode | None
    """The node whose title the document carries; `None` for the front matter."""
    blocks: tuple[Block, ...]


@dataclass(frozen=True, slots=True)
class ExcludedSection:
    node: OutlineNode
    first_page: int | None
    last_page: int | None


@dataclass(slots=True)
class DocumentPlan:
    documents: list[PlannedDocument] = field(default_factory=list)
    document_of_node: dict[int, str] = field(default_factory=dict)
    """Node order → outline path of the document that holds its heading (or, for a node
    without text of its own, its nearest ancestor's)."""
    excluded_orders: set[int] = field(default_factory=set)
    excluded: list[ExcludedSection] = field(default_factory=list)
    split_for_size: list[tuple[OutlineNode, int]] = field(default_factory=list)
    """Each split node and its document's size in characters before the split."""
    over_size_limit: list[tuple[str, int]] = field(default_factory=list)


def plan_documents(
    blocks: Sequence[Block], tree: OutlineTree, source: ReportSource
) -> DocumentPlan:
    settings = source.settings
    owners = _owners(blocks, tree)
    excluded_orders = {
        node.order
        for node in tree.nodes
        if any(source.is_excluded(ancestor.title) for ancestor in tree.ancestors(node.order))
    }
    subtrees = _subtrees(tree)
    plan = DocumentPlan()
    for node in tree.nodes:
        if node.order in excluded_orders and node.parent not in excluded_orders:
            pages = [
                block.first_page
                for block, owner in zip(blocks, owners, strict=True)
                if owner in subtrees[node.order]
            ]
            plan.excluded.append(
                ExcludedSection(node, min(pages, default=None), max(pages, default=None))
            )
    kept = [
        (block, owner)
        for block, owner in zip(blocks, owners, strict=True)
        if owner is None or owner not in excluded_orders
    ]
    plan.excluded_orders = excluded_orders
    planner = _Planner(
        tree,
        kept,
        (settings.document_outline_level, settings.maximum_document_characters),
        plan,
    )
    front = [block for block, owner in kept if owner is None]
    if front:
        titled = _with_title(front, _report_title_block(source, front))
        planner.add_document(FRONT_MATTER_PATH, None, titled, None)
    for node in tree.nodes:
        if node.parent is None and node.order not in excluded_orders:
            planner.plan_node(node)
    # A node without text of its own (a part with no introduction, a bookmark of a heading
    # it shares) is held where reading goes on: its first descendant's document, else its
    # nearest ancestor's.
    for node in tree.nodes:
        if node.order in excluded_orders or node.order in plan.document_of_node:
            continue
        holder = next(
            (
                plan.document_of_node[order]
                for order in sorted(subtrees[node.order])
                if order in plan.document_of_node
            ),
            None,
        ) or next(
            (
                plan.document_of_node[ancestor.order]
                for ancestor in tree.ancestors(node.order)[1:]
                if ancestor.order in plan.document_of_node
            ),
            None,
        )
        if holder is not None:
            plan.document_of_node[node.order] = holder
    return plan


def _owners(blocks: Sequence[Block], tree: OutlineTree) -> list[int | None]:
    owners: list[int | None] = []
    current: int | None = None
    for block in blocks:
        if block.kind is BlockKind.HEADING and block.outline_orders:
            orders = [order for order in block.outline_orders if order < len(tree.nodes)]
            if orders:
                current = max(orders, key=lambda order: (tree.node(order).depth, order))
        owners.append(current)
    return owners


def _subtrees(tree: OutlineTree) -> dict[int, set[int]]:
    """Each node's order → the orders of the node and all its descendants."""
    subtrees: dict[int, set[int]] = {node.order: set() for node in tree.nodes}
    for node in tree.nodes:
        for ancestor in tree.ancestors(node.order):
            subtrees[ancestor.order].add(node.order)
    return subtrees


class _Planner:
    def __init__(
        self,
        tree: OutlineTree,
        kept: list[tuple[Block, int | None]],
        limits: tuple[int, int],
        plan: DocumentPlan,
    ) -> None:
        """`limits`: the document outline level and the maximum document characters."""
        self._tree = tree
        self._subtrees = _subtrees(tree)
        self._kept = kept
        self._excluded = plan.excluded_orders
        self._document_level, self._maximum_characters = limits
        self._plan = plan

    def plan_node(self, node: OutlineNode, *, forced: bool = False) -> None:
        children = [c for c in self._tree.children(node.order) if c.order not in self._excluded]
        if forced or node.depth >= self._document_level or not children:
            self._plan_subtree(node, children)
            return
        self._plan_intro(node)
        for child in children:
            self.plan_node(child)

    def _plan_subtree(self, node: OutlineNode, children: list[OutlineNode]) -> None:
        orders = self._subtrees[node.order]
        blocks = [block for block, owner in self._kept if owner in orders]
        if not blocks:
            return
        title = _title_block(node, blocks)
        length = len(lay_out_text(_with_title(blocks, title), _level(title)).text)
        if length <= self._maximum_characters or not children:
            if length > self._maximum_characters:
                self._plan.over_size_limit.append((node.path, length))
            self.add_document(node.path, node, _with_title(blocks, title), orders)
            return
        self._plan.split_for_size.append((node, length))
        self._plan_intro(node)
        for child in children:
            self.plan_node(child, forced=True)

    def _plan_intro(self, node: OutlineNode) -> None:
        own = [block for block, owner in self._kept if owner == node.order]
        if any(block.kind is not BlockKind.HEADING for block in own):
            titled = _with_title(own, _title_block(node, own))
            self.add_document(node.path + INTRO_SUFFIX, node, titled, {node.order})

    def add_document(
        self, path: str, node: OutlineNode | None, blocks: list[Block], orders: set[int] | None
    ) -> None:
        """Add a document of `blocks`, which start with its title heading."""
        self._plan.documents.append(PlannedDocument(path, node, tuple(blocks)))
        for order in orders or ():
            self._plan.document_of_node.setdefault(order, path)


def _with_title(blocks: list[Block], title: Block | None) -> list[Block]:
    return blocks if title is None else [title, *blocks]


def _level(title: Block | None) -> int:
    return 1 if title is None or title.heading_level is None else title.heading_level


def _title_block(node: OutlineNode, blocks: Sequence[Block]) -> Block | None:
    """A title heading to put first, if the blocks do not start with one."""
    if blocks and blocks[0].kind is BlockKind.HEADING:
        return None
    page = blocks[0].first_page if blocks else (node.page_number or 1)
    return Block(
        BlockKind.HEADING,
        (BlockLine(node.title, (PageStart(0, page),)),),
        heading_level=node.depth,
        heading_source=HeadingSource.BOOKMARK_TITLE,
        outline_orders=(node.order,),
    )


def _report_title_block(source: ReportSource, blocks: Sequence[Block]) -> Block | None:
    if blocks and blocks[0].kind is BlockKind.HEADING:
        return None
    return Block(
        BlockKind.HEADING,
        (BlockLine(source.title, (PageStart(0, blocks[0].first_page),)),),
        heading_level=1,
        heading_source=HeadingSource.REPORT_TITLE,
    )
