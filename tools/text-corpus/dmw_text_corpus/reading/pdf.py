"""PDF page by page with pdfminer.six: each text box a paragraph, the pages joined by a
blank line, and where each page starts kept for the page map. A page without text has no
text layer (a scan): it is noted, since the converter does no OCR."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTTextContainer

from dmw_text_corpus.reading.text import ReadFile, normalised_text

if TYPE_CHECKING:
    from pathlib import Path


def read_pdf(path: Path) -> ReadFile:
    parts: list[str] = []
    page_starts: list[int] = []
    empty_pages: list[int] = []
    offset = 0
    for number, layout in enumerate(extract_pages(path, laparams=LAParams()), start=1):
        boxes = [element.get_text() for element in layout if isinstance(element, LTTextContainer)]
        page_text = normalised_text("\n".join(boxes))
        if parts:
            offset += 2  # the blank line between pages
        page_starts.append(offset)
        if not page_text:
            empty_pages.append(number)
        parts.append(page_text)
        offset += len(page_text)
    return ReadFile(
        text="\n\n".join(parts),
        page_starts=tuple(page_starts),
        empty_pages=tuple(empty_pages),
    )
