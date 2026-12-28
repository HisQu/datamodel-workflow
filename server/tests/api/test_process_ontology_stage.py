"""Spec (gate speed (b), 28 Dec 2026): the update test starts from a file in the repository, so what
the file was built from is recorded beside it. Where that differs from now, or the file is not the
one recorded, a test fails at once, names what differs and says how to rebuild it. No database."""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, Final

import httpx2
import pytest

from dmw.kernel.json_forms import readable_json_bytes
from tests.api import process_ontology_stage
from tests.api.process_ontology_stage import (
    ARCHIVE,
    EMPTIED,
    LEFT_OUT,
    REBUILD,
    RECORD,
    STATES,
    Record,
    Stage,
    built_from,
    checked_record,
    listed,
    settle,
    write_record,
)
from tests.stored_state import StoredState

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue


@pytest.fixture
def states(tmp_path: Path) -> Path:
    """A fictional stored stage whose record is right."""
    (tmp_path / ARCHIVE).write_bytes(b"a fictional state")
    write_record(tmp_path, Stage(StoredState(tmp_path), "library", "project"), tmp_path / ARCHIVE)
    assert checked_record(tmp_path, built_from()).library == "library"
    return tmp_path


def test_the_stored_stage_was_built_from_what_is_here_now() -> None:
    checked_record(STATES, built_from())


@pytest.mark.parametrize(
    "changed",
    [
        "commit that loads the project",
        "commit that upgrades it",
        "commit whose seed updates it",
        "who signs in",
        "collections emptied",
        "files left out",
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


def test_a_name_moved_from_one_exclusion_to_the_other_is_a_change(
    states: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(process_ontology_stage, "EMPTIED", (*EMPTIED, LEFT_OUT[0]))
    monkeypatch.setattr(process_ontology_stage, "LEFT_OUT", LEFT_OUT[1:])

    with pytest.raises(AssertionError, match=r"collections emptied: [\s\S]*files left out: "):
        checked_record(states, built_from())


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

    with pytest.raises(AssertionError, match=rf"{missing} is not in [\s\S]*{REBUILD}"):
        checked_record(states, built_from())


@pytest.mark.parametrize("field", [field.name for field in fields(Record)])
def test_a_record_without_one_of_its_fields_fails(states: Path, field: str) -> None:
    record = json.loads((states / RECORD).read_bytes())
    del record[field]
    (states / RECORD).write_bytes(readable_json_bytes(record))

    with pytest.raises(AssertionError, match=rf"{field}: Field required[\s\S]*{REBUILD}"):
        checked_record(states, built_from())


TITLES: Final[list[JsonValue]] = ["an old title", "a new one"]


@pytest.fixture
def rebuild(states: Path, tmp_path_factory: pytest.TempPathFactory) -> Rebuild:
    """A fictional stored stage whose file unpacks, and a rebuild of it."""
    empty = StoredState(tmp_path_factory.mktemp("empty"))
    empty.pack(states / ARCHIVE, emptied=(), left_out=())
    write_record(states, Stage(empty, "library", "project"), states / ARCHIVE)
    made = tmp_path_factory.mktemp("made") / "made.tar.xz"
    made.write_bytes((states / ARCHIVE).read_bytes())
    return Rebuild(states, made, tmp_path_factory.mktemp("results"))


@dataclass(frozen=True, slots=True)
class Rebuild:
    states: Path
    made: Path
    results: Path

    def settle(self, titles: list[JsonValue], **more: JsonValue) -> None:
        """Ends it: of the stage it made the release answers `titles` and `more`, of the stored one
        TITLES."""
        built = Stage(StoredState(self.results), "another library", "another project")
        settle(
            built,
            self.made,
            self.results,
            lambda stage: {"titles": titles, **more} if stage == built else {"titles": TITLES},
            self.states,
        )


def test_a_rebuild_with_the_same_answers_leaves_only_a_new_record(rebuild: Rebuild) -> None:
    rebuild.settle(TITLES)

    assert [path.name for path in rebuild.results.iterdir()] == [RECORD]
    record = _read(rebuild.results / RECORD)
    assert record == _read(rebuild.states / RECORD), "it is the stored file's record"


@pytest.mark.parametrize(
    ("missing", "told"),
    [
        (None, "/titles: only stored: an old title"),
        (RECORD, f"{RECORD} is not in "),
        (ARCHIVE, f"{ARCHIVE} is not in "),
    ],
)
def test_a_rebuild_without_the_same_answers_fails_and_keeps_what_it_made(
    rebuild: Rebuild, missing: str | None, told: str
) -> None:
    if missing is not None:
        (rebuild.states / missing).unlink()

    with pytest.raises((AssertionError, ValueError), match=told):
        rebuild.settle(["a new one"])

    assert (rebuild.results / ARCHIVE).read_bytes() == rebuild.made.read_bytes()
    assert _read(rebuild.results / RECORD)["library"] == "another library"


def test_an_answer_that_says_nothing_is_not_a_missing_one(rebuild: Rebuild) -> None:
    with pytest.raises(AssertionError, match="/note: stored nothing, made None"):
        rebuild.settle(TITLES, note=None)

    assert (rebuild.results / ARCHIVE).is_file()


def _read(path: Path) -> dict[str, JsonValue]:
    record: dict[str, JsonValue] = json.loads(path.read_bytes())
    return record


# Spec (review 1 of the package, 28 Dec 2026): the release of 10 Dec lists 50 entries unless asked
# for more, and at most 500, without saying so; the library's project has 93 merged change sets.
@pytest.mark.parametrize(("held", "whole"), [(93, True), (499, True), (500, False), (700, False)])
def test_a_list_is_read_whole_or_refused(held: int, *, whole: bool) -> None:
    def answer(request: httpx2.Request) -> httpx2.Response:
        limit = min(int(request.url.params.get("limit", "50")), 500)
        return httpx2.Response(200, json=[{"title": f"{number}"} for number in range(held)][:limit])

    with httpx2.Client(transport=httpx2.MockTransport(answer), base_url="http://old") as client:
        if whole:
            titles = [entry["title"] for entry in listed(client, {}, "/api/list", state="merged")]
            assert titles == [f"{number}" for number in range(held)]
        else:
            with pytest.raises(AssertionError, match="may list more than its 500 entries"):
                listed(client, {}, "/api/list")
