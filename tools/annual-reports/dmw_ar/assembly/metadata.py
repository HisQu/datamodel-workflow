"""Document metadata (ingestion IN-6): string to string, as the import format requires.

`pages` is compact JSON text, one entry per PDF page whose text the document holds:
`[[30,"28",0],[31,"29",4120]]` is PDF page, printed page number (or `""`), and the
code-point offset where that page's text starts. Any span maps to its page by a binary
search over the offsets. Pure.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw_ar import CONVERTER_NAME, CONVERTER_VERSION

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw_ar.assembly.text_layout import LaidOutText
    from dmw_ar.reports import ReportSource

CONVERTER_LABEL: Final = f"{CONVERTER_NAME} {CONVERTER_VERSION}"


def page_offsets(laid_out: LaidOutText) -> list[tuple[int, int]]:
    """(PDF page, offset where its text starts) for each page, in text order."""
    first: dict[int, int] = {}
    for placed in laid_out.blocks:
        for line, placed_line in zip(placed.block.lines, placed.lines, strict=True):
            for start in line.page_starts:
                offset = placed_line.start + start.offset
                if start is placed.block.lines[0].page_starts[0]:
                    offset = placed.start
                first.setdefault(start.page_number, offset)
    return sorted(first.items(), key=lambda item: (item[1], item[0]))


@dataclass(frozen=True, slots=True)
class DocumentPlace:
    """Where a document sits in its report."""

    part: str
    """The top-level outline title."""
    part_type: str
    section: str
    """The document's own outline title."""
    outline_path: str


def document_metadata(
    source: ReportSource, laid_out: LaidOutText, labels: Mapping[int, str], place: DocumentPlace
) -> dict[str, str]:
    offsets = page_offsets(laid_out)
    pdf_pages = [page for page, _ in offsets]
    first_label = labels.get(min(pdf_pages), "") if pdf_pages else ""
    last_label = labels.get(max(pdf_pages), "") if pdf_pages else ""
    return {
        **report_metadata(source),
        "outline_path": place.outline_path,
        "pages": json.dumps(
            [[page, labels.get(page, ""), offset] for page, offset in offsets],
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        "part": place.part,
        "part_type": place.part_type,
        "pdf_pages": _range(str(min(pdf_pages)), str(max(pdf_pages))) if pdf_pages else "",
        "printed_pages": _range(first_label, last_label) if first_label and last_label else "",
        "section": place.section,
    }


def report_metadata(source: ReportSource) -> dict[str, str]:
    """The fields every document of a report shares."""
    return {
        "company": source.company,
        "converter": CONVERTER_LABEL,
        "fiscal_year": str(source.fiscal_year),
        "language": source.language,
        "report_id": source.id,
        "report_title": source.title,
        "source_sha256": source.sha256,
        "source_url": source.url,
    }


def _range(first: str, last: str) -> str:
    return first if first == last else f"{first}-{last}"
