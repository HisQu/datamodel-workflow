"""HTML and DOCX as Markdown: Beautiful Soup parses, markdownify writes ATX headings
(`## Title`), so the `headings` rules find them; mammoth turns DOCX heading styles into
HTML headings first. Text stays as written: links keep their text, not their address;
bold and italics lose their marks; images and scripts go."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import mammoth
from bs4 import BeautifulSoup
from markdownify import MarkdownConverter

from dmw_text_corpus.reading.text import ReadFile, normalised_text

if TYPE_CHECKING:
    from pathlib import Path

_DROPPED_TAGS: Final = ("script", "style", "noscript", "template", "head")
_CONVERTER: Final = MarkdownConverter(
    heading_style="ATX",
    bullets="-",
    strip=["a", "img", "b", "strong", "i", "em", "u", "span", "font"],
    escape_asterisks=False,
    escape_underscores=False,
    escape_misc=False,
)
"""Text as written, for annotation: no Markdown escapes and no inline emphasis marks."""


def read_html(path: Path) -> ReadFile:
    return _from_html(path.read_bytes())


def read_docx(path: Path) -> ReadFile:
    with path.open("rb") as file:
        result = mammoth.convert_to_html(file)
    html = str(result.value)
    notes = tuple(sorted({str(message.message) for message in result.messages}))
    converted = _from_html(f"<html><body>{html}</body></html>".encode())
    return ReadFile(text=converted.text, notes=notes)


def _from_html(content: bytes) -> ReadFile:
    soup = BeautifulSoup(content, "html.parser")
    title_tag = soup.find("title")
    title = title_tag.get_text(" ", strip=True) if title_tag is not None else ""
    html_tag = soup.find("html")
    language = html_tag.get("lang") if html_tag is not None else None
    for tag in soup.find_all(_DROPPED_TAGS):
        tag.decompose()
    body = soup.find("body") or soup
    markdown = str(_CONVERTER.convert_soup(body))
    return ReadFile(
        text=normalised_text(markdown),
        title=title or None,
        language=language.strip() or None if isinstance(language, str) else None,
    )
