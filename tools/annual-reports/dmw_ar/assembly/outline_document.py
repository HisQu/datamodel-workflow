"""The outline document of a report: key `<report id>/outline` (ingestion IN-3).

One line per outline node, under the report's title, so agents can find their way:

    # Geschäftsbericht 2025

    1 An unsere Aktionäre · S. 4 (PDF 6) · excluded

    3.2 Wirtschaftsbericht · S. 52 (PDF 54) · bayer-2025-de/3.2

Pre-split segments: `section` → leading `heading` → `entry.N` per node, nested by level
(an entry spans its line and its descendants' lines). Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw_ar.assembly.segments import SegmentNode
from dmw_ar.assembly.text_layout import BLOCK_SEPARATOR, HEADING_MARK

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw_ar.assembly.documents import DocumentPlan
    from dmw_ar.assembly.outline_tree import OutlineTree
    from dmw_ar.reports import ReportSource

OUTLINE_KEY_SUFFIX: Final = "outline"
EXCLUDED_MARK: Final = "excluded"
NO_TEXT_MARK: Final = "no text"
_MAXIMUM_ENTRY_DEPTH: Final = 7
"""Entries nest at most this deep, so the tree stays within `maximum_segment_depth` (8)."""


@dataclass(frozen=True, slots=True)
class OutlineDocument:
    text: str
    pre_split: SegmentNode
    fallback: SegmentNode


def outline_document(
    source: ReportSource, tree: OutlineTree, plan: DocumentPlan, labels: Mapping[int, str]
) -> OutlineDocument:
    title = f"{HEADING_MARK} {source.title}"
    parts = [title]
    position = len(title)
    pre_split = SegmentNode("section", None, 0, 0)
    fallback = SegmentNode("section", None, 0, 0)
    pre_split.add("heading", len(HEADING_MARK) + 1, len(title), leading=True)
    fallback.add("heading", 0, len(title), leading=True)
    open_entries: list[tuple[int, SegmentNode]] = []
    for node in tree.nodes:
        document_path = plan.document_of_node.get(node.order)
        if document_path is not None:
            holder = f"{source.id}/{document_path}"
        else:
            holder = EXCLUDED_MARK if node.order in plan.excluded_orders else NO_TEXT_MARK
        line = _entry_line(node.path, node.title, node.page_number, holder, labels)
        start = position + len(BLOCK_SEPARATOR)
        end = start + len(line)
        parts.extend((BLOCK_SEPARATOR, line))
        position = end
        fallback.add("block", start, end)
        depth = min(node.depth, _MAXIMUM_ENTRY_DEPTH)
        while open_entries and open_entries[-1][0] >= depth:
            open_entries.pop()
        for _, entry in open_entries:
            entry.end = end
        parent = open_entries[-1][1] if open_entries else pre_split
        open_entries.append((depth, parent.add("entry", start, end)))
    text = "".join(parts)
    pre_split.end = fallback.end = len(text)
    return OutlineDocument(text, pre_split, fallback)


def _entry_line(
    path: str, title: str, page_number: int | None, holder: str, labels: Mapping[int, str]
) -> str:
    if page_number is None:
        where = "no page"
    elif label := labels.get(page_number):
        where = f"S. {label} (PDF {page_number})"
    else:
        where = f"PDF {page_number}"
    return f"{path} {title or '(untitled)'} · {where} · {holder}"
