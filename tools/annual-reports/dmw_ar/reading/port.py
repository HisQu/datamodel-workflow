"""The `PdfReader` port: what the converter needs from a PDF library (ingestion IN-2).

The pdfplumber adapter (`pdfplumber_reader.py`) is the only implementation; another
backend (Docling, for hard tables) can replace it without touching layout or assembly.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pathlib import Path

    from dmw_ar.reading.model import ReportContent


class PdfReader(Protocol):
    def read(self, path: Path) -> ReportContent:
        """The report's pages, outline and labels. Raises if the PDF cannot be opened;
        a page that cannot be parsed comes back with `unreadable_reason` set."""
        ...
