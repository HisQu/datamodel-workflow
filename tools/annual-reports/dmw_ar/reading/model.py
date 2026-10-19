"""What a `PdfReader` returns: a report's pages as positioned lines, its outline and labels.

The reader releases each page's PDF objects at once, so a report is held as compact lines,
never as a parsed PDF. Everything after the reader (`layout/`, `assembly/`) reads only
these types, so it is pure and testable without PDFs.

Coordinates are PDF points from the page's top left corner, as pdfplumber gives them.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True, order=True)
class TextStyle:
    """Font and size of a run of text: the signal for headings."""

    size_tenths: int
    """Font size in tenths of a point, so styles compare and hash exactly."""
    font: str
    """Font name without its subset prefix (`ABCDEF+`)."""

    @property
    def size(self) -> float:
        return self.size_tenths / 10

    def label(self) -> str:
        return f"{self.font} {self.size:g}pt"


@dataclass(frozen=True, slots=True)
class LineCell:
    """Words of one line that belong together: wide gaps separate cells."""

    x0: float
    x1: float
    text: str


@dataclass(frozen=True, slots=True)
class PageLine:
    page_number: int
    """1-based physical page number in the PDF."""
    top: float
    bottom: float
    x0: float
    x1: float
    cells: tuple[LineCell, ...]
    style: TextStyle
    """The style of most of the line's characters."""
    aside: bool = False
    """In a narrow side column (a margin note), not in the main text."""

    @property
    def text(self) -> str:
        return " ".join(cell.text for cell in self.cells)

    @property
    def height(self) -> float:
        return self.bottom - self.top


@dataclass(frozen=True, slots=True)
class PageContent:
    page_number: int
    width: float
    height: float
    lines: tuple[PageLine, ...]
    """In reading order: column by column, each top to bottom (`reading/lines.py`)."""
    label: str | None
    """The printed page number from the PDF's page labels, if it has them."""
    column_count: int
    image_count: int
    rotated_characters: int
    """Characters not set upright (vertical margin labels and such); not in `lines`."""
    unreadable_reason: str | None = None
    """Why the page could not be read, if it could not; then `lines` is empty."""


@dataclass(frozen=True, slots=True)
class OutlineEntry:
    """One bookmark of the PDF's outline, in outline order."""

    order: int
    level: int
    """1 for top-level bookmarks."""
    title: str
    page_number: int | None
    """`None` if the bookmark's target cannot be resolved to a page of this PDF."""
    top: float | None
    """Where on the page the bookmark points (its view position), if it says."""


@dataclass(frozen=True, slots=True)
class ReportContent:
    """A whole report as the reader returns it."""

    page_count: int
    title: str | None
    """The document information's title, if any."""
    language_tag: str | None
    """The catalog's `/Lang`, if any; often wrong, so only compared, never used."""
    outline: tuple[OutlineEntry, ...]
    has_outline: bool
    pages: tuple[PageContent, ...]
