"""Reading one file into normalised text: plain text and Markdown as they are, HTML and DOCX
as Markdown, PDF page by page. Each reader is an established library behind one function."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw_text_corpus.formats import FORMAT_BY_SUFFIX
from dmw_text_corpus.reading.markup import read_docx, read_html
from dmw_text_corpus.reading.pdf import read_pdf
from dmw_text_corpus.reading.plain import read_plain
from dmw_text_corpus.reading.text import ReadFile, normalised_text

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

__all__ = ["ReadFile", "normalised_text", "read_file"]

_READERS: Final[dict[str, Callable[[Path], ReadFile]]] = {
    "docx": read_docx,
    "html": read_html,
    "md": read_plain,
    "pdf": read_pdf,
    "txt": read_plain,
}
"""Reader by format name (`formats.FORMAT_BY_SUFFIX`)."""


def read_file(path: Path) -> tuple[str, ReadFile]:
    """The file's format name and its text; `KeyError` for a suffix no reader takes."""
    format_name = FORMAT_BY_SUFFIX[path.suffix.lower()]
    return format_name, _READERS[format_name](path)
