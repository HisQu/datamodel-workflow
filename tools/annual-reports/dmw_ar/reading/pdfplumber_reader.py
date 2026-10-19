"""The `PdfReader` adapter on pdfplumber (MIT) and pdfminer.six (MIT).

Each page is parsed, reduced to its upright words, grouped into lines (`lines.py`), and
released (`Page.close`) before the next, so memory holds one parsed page plus the report's
text. A page that fails to parse becomes an unreadable page; the others are still read.
The outline with view positions and the page labels come from pdfminer's document, which
pdfplumber has already opened, so the file is parsed once (ingestion IN-2 names pypdfium2
for them; see README.md).
"""

from __future__ import annotations

from itertools import islice
from typing import TYPE_CHECKING, Final

import pdfplumber
from pdfminer.pdfdocument import PDFNoOutlines, PDFNoPageLabels
from pdfminer.pdftypes import resolve1
from pdfminer.utils import decode_text

from dmw_ar.reading.lines import PositionedWord, build_lines
from dmw_ar.reading.model import PageContent, ReportContent, TextStyle
from dmw_ar.reading.outline import read_outline

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pdfminer.pdfdocument import PDFDocument
    from pdfplumber.page import Page

_WORD_ATTRIBUTES: Final = ["fontname", "size"]


class PdfplumberReader:
    """Reads born-digital PDFs page by page; only `page_range` (first, last), if given."""

    def __init__(self, page_range: tuple[int, int] | None = None) -> None:
        self._page_range = page_range

    def read(self, path: Path) -> ReportContent:
        selected = (
            None
            if self._page_range is None
            else list(range(self._page_range[0], self._page_range[1] + 1))
        )
        with pdfplumber.open(path, pages=selected) as pdf:
            pages = pdf.pages
            page_numbers_by_object_id = {
                int(str(page.page_obj.pageid)): page.page_number for page in pages
            }
            page_tops = {page.page_number: _mediabox_top(page) for page in pages}
            try:
                outline = read_outline(pdf.doc, page_numbers_by_object_id, page_tops)
                has_outline = True
            except PDFNoOutlines:
                outline, has_outline = (), False
            page_count = _page_count(pdf.doc, len(pages))
            labels = _page_labels(pdf.doc, page_count)
            return ReportContent(
                page_count=page_count,
                title=_text_value(pdf.metadata.get("Title")),
                language_tag=_text_value(resolve1(pdf.doc.catalog.get("Lang"))),
                outline=outline,
                has_outline=has_outline,
                pages=tuple(_read_pages(pages, [labels[page.page_number - 1] for page in pages])),
            )


def _read_pages(pages: list[Page], labels: list[str | None]) -> Iterator[PageContent]:
    for page, label in zip(pages, labels, strict=True):
        try:
            yield _read_page(page, label)
        except Exception as error:  # noqa: BLE001 - one damaged page must not stop the report
            yield PageContent(
                page_number=page.page_number,
                width=float(page.width),
                height=float(page.height),
                lines=(),
                label=label,
                column_count=0,
                image_count=0,
                rotated_characters=0,
                unreadable_reason=f"{type(error).__name__}: {error}"[:300],
            )
        finally:
            page.close()


def _read_page(page: Page, label: str | None) -> PageContent:
    upright_words: list[PositionedWord] = []
    rotated_characters = 0
    for word in page.extract_words(use_text_flow=False, extra_attrs=_WORD_ATTRIBUTES):
        text = str(word["text"])
        if not word["upright"]:
            rotated_characters += len(text)
            continue
        upright_words.append(
            PositionedWord(
                text=text,
                x0=float(word["x0"]),
                x1=float(word["x1"]),
                top=float(word["top"]),
                bottom=float(word["bottom"]),
                style=TextStyle(
                    size_tenths=round(float(word["size"]) * 10),
                    font=_font_name(str(word["fontname"])),
                ),
            )
        )
    built = build_lines(page.page_number, (float(page.width), float(page.height)), upright_words)
    return PageContent(
        page_number=page.page_number,
        width=float(page.width),
        height=float(page.height),
        lines=built.lines,
        label=label,
        column_count=built.column_count,
        image_count=len(page.images),
        rotated_characters=rotated_characters,
    )


def _page_count(document: PDFDocument, read_pages: int) -> int:
    """All pages of the PDF, also when only some are read."""
    tree = resolve1(document.catalog.get("Pages"))
    count = resolve1(tree.get("Count")) if isinstance(tree, dict) else None
    return count if isinstance(count, int) and count >= read_pages else read_pages


def _page_labels(document: PDFDocument, page_count: int) -> list[str | None]:
    try:
        labels = [str(label) for label in islice(document.get_page_labels(), page_count)]
    except PDFNoPageLabels:
        return [None] * page_count
    return [*labels, *([None] * (page_count - len(labels)))]


def _font_name(font_name: str) -> str:
    """Without the subset prefix: `ABCDEF+Arial-Bold` is `Arial-Bold`."""
    prefix, separator, rest = font_name.partition("+")
    return rest if separator and len(prefix) == 6 and prefix.isupper() else font_name


def _mediabox_top(page: Page) -> float:
    """The top edge of the page's media box in PDF space, where destinations' `top` is."""
    mediabox = resolve1(page.page_obj.attrs.get("MediaBox"))
    if isinstance(mediabox, list) and len(mediabox) == 4:
        values = [resolve1(value) for value in mediabox]
        if all(isinstance(value, int | float) for value in values):
            return float(max(values[1], values[3]))
    return float(page.height)


def _text_value(value: object) -> str | None:
    if isinstance(value, bytes):
        value = decode_text(value)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None
