"""Plain text and Markdown: UTF-8 if it is, else charset-normalizer's best guess, noted."""

from __future__ import annotations

from typing import TYPE_CHECKING

from charset_normalizer import from_bytes

from dmw_text_corpus.reading.text import ReadFile, normalised_text

if TYPE_CHECKING:
    from pathlib import Path


class UnreadableTextError(ValueError):
    """No encoding fits the bytes."""


def read_plain(path: Path) -> ReadFile:
    raw = path.read_bytes()
    try:
        return ReadFile(text=normalised_text(raw.decode("utf-8-sig")))
    except UnicodeDecodeError:
        pass
    best = from_bytes(raw).best()
    if best is None:
        message = "no text encoding fits the file"
        raise UnreadableTextError(message)
    return ReadFile(
        text=normalised_text(str(best)),
        notes=(f"not UTF-8; read as {best.encoding}",),
    )
