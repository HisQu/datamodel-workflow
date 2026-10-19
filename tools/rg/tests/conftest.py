"""Shared fixtures: the tiny RG source (shortened entries in v1's format) and its conversion.

`fixtures/rg_source` holds a few entries per volume, each chosen for one case: a normal
entry, two subentries, an empty subentry, a missing head, a key out of order, a
non-standard key, a non-ASCII character, a U+FFFD, and RG 10 entries with entities and
without subentries.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import pytest

from dmw_rg.conversion import convert_corpus

FIXTURE_SOURCE_DIRECTORY: Final = Path(__file__).parent / "fixtures" / "rg_source"


@pytest.fixture
def converted_directory(tmp_path: Path) -> Path:
    output_directory = tmp_path / "converted"
    convert_corpus(FIXTURE_SOURCE_DIRECTORY, output_directory)
    return output_directory
