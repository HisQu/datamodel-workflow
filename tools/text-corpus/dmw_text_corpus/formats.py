"""The file formats the converter reads, by lower-case suffix: the one list the rules, the
readers and the JSON Schema's `file_suffixes` enum follow (a test compares them)."""

from __future__ import annotations

from typing import Final

FORMAT_BY_SUFFIX: Final = {
    ".docx": "docx",
    ".htm": "html",
    ".html": "html",
    ".markdown": "md",
    ".md": "md",
    ".pdf": "pdf",
    ".txt": "txt",
}
