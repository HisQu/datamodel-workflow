"""Findings: what the converter noticed and could not take from the PDF with certainty.

Nothing is repaired or guessed silently. Each finding goes into `findings.jsonl`, and the
manifest counts them by code. Severity (ingestion IN-7):

- `error`: content left out or wrong: a report, a page or a bookmark is left out.
- `warning`: carried, but probably damaged or placed by assumption.
- `info`: a fact, or a guess worth checking.

The codes of ingestion IN-7 come first; the others were added while converting the demo
reports (see README.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from dmw_ar.output import JsonValue


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class FindingCode(StrEnum):
    OUTLINE_MISSING = "outline_missing"
    """The PDF has no bookmarks: the report is one document, headings from fonts only."""
    OUTLINE_PAGE_OUT_OF_RANGE = "outline_page_out_of_range"
    """A bookmark points at no page of this PDF; it is left out."""
    PAGE_WITHOUT_TEXT = "page_without_text"
    """The page has no text layer and is skipped; with images on it, it needs OCR."""
    UNMAPPED_GLYPHS = "unmapped_glyphs"
    """Over 1 % of a page's characters have no Unicode mapping (`(cid:N)` or U+FFFD)."""
    HEADING_NOT_FOUND_ON_START_PAGE = "heading_not_found_on_start_page"
    """A bookmark's heading is not on its page; its title is written where it points."""
    TABLE_RAGGED_ROWS = "table_ragged_rows"
    """Cells of a row fell into one column of the table's grid and were joined."""
    CHART_TEXT_SUSPECTED = "chart_text_suspected"
    """Many short figures outside tables: probably labels of a chart, carried as text."""
    TABLE_CONTINUES_ON_NEXT_PAGE = "table_continues_on_next_page"
    """A table ends a page and one with as many columns starts the next: kept as two."""
    PIPE_IN_CELL = "pipe_in_cell"
    """A `|` inside a table cell, written as `¦`."""
    SECTION_EXCLUDED = "section_excluded"
    """A chapter about named persons (or another excluded title) is left out."""
    DOCUMENT_SPLIT_FOR_SIZE = "document_split_for_size"
    """A chapter over the size limit became one document per next-level section."""
    DOCUMENT_OVER_SIZE_LIMIT = "document_over_size_limit"
    """A document is over the size limit and has no outline level left to split at."""
    SOURCE_MISSING = "source_missing"
    """The PDF is not in the PDF directory; fetch it first. The report is left out."""
    SOURCE_HASH_MISMATCH = "source_hash_mismatch"
    """The PDF is not the one reports.toml pins (SHA-256). The report is left out."""
    SOURCE_UNREADABLE = "source_unreadable"
    """The PDF cannot be opened. The report is left out."""
    PAGE_UNREADABLE = "page_unreadable"
    """The page could not be parsed; its text is left out."""
    ROTATED_TEXT_LEFT_OUT = "rotated_text_left_out"
    """Text not set upright (margin labels, axis titles) is left out."""
    HEADINGS_FROM_LAYOUT = "headings_from_layout"
    """Headings recognised by their font, with the styles used and examples: a guess."""
    BOOKMARKS_SHARE_A_HEADING = "bookmarks_share_a_heading"
    """Several bookmarks point at one heading line; they start there together."""
    PAGE_FURNITURE_REMOVED = "page_furniture_removed"
    """Running headers, footers and page numbers left out, each text with its page count."""
    COLUMNS_DETECTED = "columns_detected"
    """Pages read as several columns (asides after the main text): worth a look."""
    LANGUAGE_TAG_DIFFERS = "language_tag_differs"
    """The PDF's language tag differs from the language in reports.toml, which is used."""


SEVERITY_OF: Final[dict[FindingCode, Severity]] = {
    FindingCode.OUTLINE_MISSING: Severity.WARNING,
    FindingCode.OUTLINE_PAGE_OUT_OF_RANGE: Severity.ERROR,
    FindingCode.PAGE_WITHOUT_TEXT: Severity.ERROR,
    FindingCode.UNMAPPED_GLYPHS: Severity.WARNING,
    FindingCode.HEADING_NOT_FOUND_ON_START_PAGE: Severity.WARNING,
    FindingCode.TABLE_RAGGED_ROWS: Severity.WARNING,
    FindingCode.CHART_TEXT_SUSPECTED: Severity.WARNING,
    FindingCode.TABLE_CONTINUES_ON_NEXT_PAGE: Severity.INFO,
    FindingCode.PIPE_IN_CELL: Severity.INFO,
    FindingCode.SECTION_EXCLUDED: Severity.INFO,
    FindingCode.DOCUMENT_SPLIT_FOR_SIZE: Severity.INFO,
    FindingCode.DOCUMENT_OVER_SIZE_LIMIT: Severity.WARNING,
    FindingCode.SOURCE_MISSING: Severity.ERROR,
    FindingCode.SOURCE_HASH_MISMATCH: Severity.ERROR,
    FindingCode.SOURCE_UNREADABLE: Severity.ERROR,
    FindingCode.PAGE_UNREADABLE: Severity.ERROR,
    FindingCode.ROTATED_TEXT_LEFT_OUT: Severity.WARNING,
    FindingCode.HEADINGS_FROM_LAYOUT: Severity.INFO,
    FindingCode.BOOKMARKS_SHARE_A_HEADING: Severity.INFO,
    FindingCode.PAGE_FURNITURE_REMOVED: Severity.INFO,
    FindingCode.COLUMNS_DETECTED: Severity.INFO,
    FindingCode.LANGUAGE_TAG_DIFFERS: Severity.INFO,
}


@dataclass(frozen=True, slots=True)
class Finding:
    code: FindingCode
    report_id: str
    pages: tuple[int, ...] = ()
    """The PDF pages concerned, if any."""
    detail: dict[str, JsonValue] = field(default_factory=dict)

    @property
    def severity(self) -> Severity:
        return SEVERITY_OF[self.code]

    def as_json_value(self) -> dict[str, JsonValue]:
        return {
            "code": self.code.value,
            "detail": self.detail,
            "pages": list(self.pages),
            "report": self.report_id,
            "severity": self.severity.value,
        }
