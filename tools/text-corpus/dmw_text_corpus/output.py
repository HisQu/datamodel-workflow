"""Deterministic output bytes and file digests.

JSON Lines records are compact JSON with sorted keys; JSON files are sorted, two-space
indented, with one trailing newline, as the server's own files (D-4). Text is written as it
is, lines end in "\\n" only. (Mirrors `tools/rg/dmw_rg/output.py` and
`tools/annual-reports/dmw_ar/output.py`: this package runs as a standalone wheel and cannot
import them; they should move into the shared package IN-7 proposes.)
"""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def json_line_bytes(value: object) -> bytes:
    """One JSON Lines record: compact, sorted keys, text as it is, one "\\n"."""
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def json_file_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def file_sha256(path: Path) -> str:
    sha256 = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            sha256.update(chunk)
    return sha256.hexdigest()
