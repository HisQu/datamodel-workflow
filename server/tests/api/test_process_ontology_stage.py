"""Spec (gate speed (b), 28 Dec 2026): the update test starts from a file in the repository, so what
the file was built from is recorded beside it. Where that differs from now, or the file is not the
one recorded, a test fails at once, names what differs and says how to rebuild it. No database."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.process_ontology_stage import (
    ARCHIVE,
    REBUILD,
    RECORD,
    STATES,
    Stage,
    built_from,
    checked_record,
    write_record,
)
from tests.stored_state import StoredState

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def states(tmp_path: Path) -> Path:
    """A fictional stored stage whose record is right."""
    (tmp_path / ARCHIVE).write_bytes(b"a fictional state")
    write_record(tmp_path, Stage(StoredState(tmp_path), "library", "project"), tmp_path / ARCHIVE)
    assert checked_record(tmp_path, built_from())["library"] == "library"
    return tmp_path


def test_the_stored_stage_was_built_from_what_is_here_now() -> None:
    checked_record(STATES, built_from())


@pytest.mark.parametrize(
    "changed",
    [
        "commit that loads the project",
        "commit that upgrades it",
        "commit whose seed updates it",
        "server/uv.lock",
        "MongoDB image",
        "Python",
        "server/tests/api/process_ontology_upgrade_support.py",
        "server/tests/api/old_release.py",
        "server/tests/content/mongo_support.py",
    ],
)
def test_a_changed_input_fails_by_name_and_says_how_to_rebuild(states: Path, changed: str) -> None:
    now = built_from()
    assert changed in now

    with pytest.raises(AssertionError) as failed:
        checked_record(states, {**now, changed: "another"})

    told = str(failed.value)
    assert f"{changed}: recorded {now[changed]}, now another" in told
    assert told.count("recorded") == 1, "only what changed is named"
    assert REBUILD in told


def test_an_input_the_record_does_not_name_fails(states: Path) -> None:
    with pytest.raises(AssertionError, match="a new input: recorded None, now 1"):
        checked_record(states, {**built_from(), "a new input": "1"})


def test_a_file_that_is_not_the_recorded_one_fails(states: Path) -> None:
    (states / ARCHIVE).write_bytes(b"another state")

    with pytest.raises(AssertionError, match=rf"{ARCHIVE}: recorded [0-9a-f]{{64}}, now "):
        checked_record(states, built_from())


@pytest.mark.parametrize("missing", [ARCHIVE, RECORD])
def test_a_missing_file_fails(states: Path, missing: str) -> None:
    (states / missing).unlink()

    with pytest.raises(AssertionError, match=rf"{missing} is not in "):
        checked_record(states, built_from())
