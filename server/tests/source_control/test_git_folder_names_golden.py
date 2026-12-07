"""Spec: content.md D-18 (live, 30 Nov; Sol round 4): Git's own folder has one rule. The names
in schema/git-folder-names/golden.json are read by the server here and by the web app's upload
filter (frontend/src/features/sources/import/uploadArchive.test.ts), so neither can drift alone."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Final

import pytest

from dmw.content.versioning.ports import names_git_folder

GOLDEN: Final = Path(__file__).resolve().parents[3] / "schema" / "git-folder-names" / "golden.json"
NAMES: Final[dict[str, list[str]]] = json.loads(GOLDEN.read_text(encoding="utf-8"))


def _read(name: str) -> str:
    """The name the file writes, with each `<U+XXXX>` read as its character."""
    return re.sub(r"<U\+([0-9A-F]{4})>", lambda found: chr(int(found[1], 16)), name)


@pytest.mark.parametrize(
    ("name", "refused"),
    [
        *((name, True) for name in NAMES["refused"]),
        *((name, False) for name in NAMES["accepted"]),  # the look-alikes
    ],
)
def test_the_server_refuses_each_golden_name_of_gits_own_folder(
    name: str, *, refused: bool
) -> None:
    assert bool(names_git_folder(_read(name))) is refused
