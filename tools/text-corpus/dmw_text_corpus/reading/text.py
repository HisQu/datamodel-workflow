"""What a reader returns, and the one normal form of text every reader ends in. Pure."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

_LINE_BREAKS: Final = re.compile(r"\r\n?|[\u2028\u2029\x0b]")
_CONTROL: Final = re.compile(r"[\x00-\x08\x0e-\x1f\x7f]")
_TRAILING_SPACE: Final = re.compile(r"[ \t\u00a0]+$", re.MULTILINE)
_BLANK_RUNS: Final = re.compile(r"\n{3,}")


@dataclass(frozen=True, slots=True)
class ReadFile:
    text: str
    """Normalised (`normalised_text`); Markdown for HTML and DOCX."""
    title: str | None = None
    """The file's own title (HTML `<title>`), if it names one."""
    language: str | None = None
    """The file's own language tag (HTML `lang`), if it names one; never guessed."""
    page_starts: tuple[int, ...] = ()
    """Code-point offset in `text` where each page starts, page 1 first; empty for formats
    without pages."""
    empty_pages: tuple[int, ...] = ()
    """Pages (from 1) without a text layer: scanned pages that need OCR."""
    notes: tuple[str, ...] = ()
    """What the reader was unsure of, for the findings (such as a guessed encoding)."""


def normalised_text(text: str) -> str:
    """NFC, `\\n` line ends, form feeds as blank lines, no other control characters, no
    trailing spaces, at most one blank line in a row, nothing around the whole."""
    text = unicodedata.normalize("NFC", text)
    text = _LINE_BREAKS.sub("\n", text).replace("\f", "\n\n")
    text = _CONTROL.sub("", text)
    text = _TRAILING_SPACE.sub("", text)
    return _BLANK_RUNS.sub("\n\n", text).strip()
