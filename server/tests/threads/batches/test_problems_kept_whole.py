"""Spec (M1-4; Johannes, 2 Dec 17:22, on store formats: "All three, with migrations
(Recommended)"): a batch item, its earlier attempts, a chunk and a maintained rebuild keep a
failure whole, as the log does: code, title, status, detail and the details that say its cause.
Records stored in the reduced shape read whole before the upgrade has run; the upgrade rewrites
each in place, never refuses at start, keeps a code DMW no longer has as `former_code`, and a
second run finds nothing. A batch item never invents a code: a step whose turn handed in no
required output fails with `output_missing` (threads.md T-7)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.ids import TurnId
from dmw.threads.batches import ProblemsKeptWholeUpgrade
from dmw.threads.batches.domain.observation import ChildStatus, ItemProblem, observe_child
from dmw.threads.batches.persistence.chunks import CHUNKS_COLLECTION_NAME, StoredChunk
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME, StoredItem
from dmw.threads.domain.path_types import NO_PERSON_INPUTS
from dmw.threads.domain.path_view import fold_path
from dmw.threads.persistence.maintained_rebuilds import (
    MAINTAINED_REBUILDS_COLLECTION_NAME,
    StoredMaintainedRebuild,
)
from dmw.threads.protocol.turns import TurnOutcome
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.support import at
from tests.threads.log_builder import OUTLINE, LogBuilder

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.persistence.documents import Document
    from dmw.kernel.persistence.ports import DatabaseConnection

_AT: Final = datetime(2026, 11, 20, tzinfo=UTC)
_BATCH: Final = uuid.UUID("0192f0c1-0000-7000-8000-0000000000b1")
_NO_USAGE: Final[dict[str, object]] = {
    "turns": 0,
    "input_tokens": None,
    "output_tokens": None,
    "cost": {},
}
_RESETS: Final = {
    "reason": "usage_limit",
    "limit": "five_hour",
    "resets_at": "2026-12-03T09:00:00Z",
}


def _item(index: int, problem: object, attempts: list[dict[str, object]]) -> dict[str, object]:
    """A batch item as the code before M1-4 wrote it."""
    return {
        "_id": f"{_BATCH}#{index}",
        "batch_id": _BATCH,
        "index": index,
        "unit": "0192f0c1-0000-7000-8000-0000000000d1@" + "a" * 40,
        "document_key": "fictional-charter",
        "segment_path": None,
        "state": "failed",
        "attempt": len(attempts) + 1,
        "thread_id": None,
        "earlier_attempts": attempts,
        "problem": problem,
        "turns": [],
        "usage": _NO_USAGE,
        "earlier_usage": _NO_USAGE,
        "automatic_requeues": 0,
        "chunk": None,
        "started_at": _AT,
        "finished_at": _AT,
        "revision": 4,
        "updated_at": _AT,
    }


def _attempt(problem: dict[str, object]) -> dict[str, object]:
    return {"attempt": 1, "thread_id": None, "state": "failed", "problem": problem}


def _chunk(problem: object) -> dict[str, object]:
    return {
        "_id": f"{_BATCH}#1",
        "batch_id": _BATCH,
        "number": 1,
        "item_indexes": [0, 1],
        "state": "failed",
        "change_set_id": None,
        "problem": problem,
        "created_at": _AT,
        "updated_at": _AT,
    }


def _rebuild(key: str, problem: object) -> dict[str, object]:
    return {
        "_id": key,
        "change_set_id": uuid.UUID("0192f0c1-0000-7000-8000-0000000000c1"),
        "head": "b" * 40,
        "project_id": uuid.UUID("0192f0c1-0000-7000-8000-0000000000c2"),
        "collection_id": uuid.UUID("0192f0c1-0000-7000-8000-0000000000c3"),
        "host": uuid.UUID("0192f0c1-0000-7000-8000-0000000000c4"),
        "attempt": 1,
        "items": [],
        "state": "failed",
        "thread_id": None,
        "problem": problem,
        "created_at": _AT,
        "revision": 2,
    }


def _reduced(code: str, step_key: str | None = "annotate") -> dict[str, object]:
    return {"code": code, "detail": "A fictional failure.", "step_key": step_key}


def _problem_of(document: dict[str, object] | None) -> dict[str, object]:
    assert document is not None
    problem = document["problem"]
    assert isinstance(problem, dict)
    return problem


# Reading the reduced shapes, before the upgrade


def test_an_item_stored_reduced_reads_whole_with_its_step() -> None:
    item = StoredItem.from_document(_item(0, _reduced("turn_interrupted"), []))

    assert item.problem == ItemProblem(
        code="turn_interrupted",
        title="Turn interrupted",
        status=503,
        detail="A fictional failure.",
        details={},
        step_key="annotate",
    )


@pytest.mark.parametrize(
    ("former", "code"),
    [
        ("turn_failed", "agent_failed"),
        ("step_failed", "output_missing"),
        ("context_over_budget", "context_limit_exceeded"),
        ("predecessor_failed", "predecessor_failed"),
    ],
)
def test_a_code_the_batches_invented_reads_as_its_registry_code(former: str, code: str) -> None:
    item = StoredItem.from_document(_item(0, _reduced(former), []))

    assert item.problem is not None
    assert item.problem.code == code
    assert item.problem.details == {}


def test_a_code_dmw_no_longer_has_reads_unclassified_and_keeps_the_old_code() -> None:
    item = StoredItem.from_document(_item(0, _reduced("fictional_retired_code"), []))

    assert item.problem is not None
    assert (item.problem.code, item.problem.title) == ("failure_unclassified", "Earlier failure")
    assert item.problem.details == {"former_code": "fictional_retired_code"}
    assert item.problem.detail == "A fictional failure."


def test_an_earlier_attempt_stored_reduced_reads_whole() -> None:
    item = StoredItem.from_document(_item(0, None, [_attempt(_reduced("connector_lost"))]))

    problem = item.earlier_attempts[0].problem
    assert problem is not None
    assert (problem.code, problem.status, problem.step_key) == ("connector_lost", 503, "annotate")


def test_a_chunk_stored_reduced_reads_whole() -> None:
    chunk = StoredChunk.from_document(_chunk(_reduced("change_set_merge_conflict", None)))

    assert chunk.problem is not None
    assert chunk.problem.title == "Change set merge conflict"


def test_a_rebuild_stored_with_a_message_reads_whole() -> None:
    stored = {"code": "item_tools_denied", "message": "The host's PC runs no item tools."}
    rebuild = StoredMaintainedRebuild.from_document(_rebuild("cs:head", stored)).record()

    assert rebuild.problem is not None
    assert rebuild.problem.code == "item_tools_denied"
    assert rebuild.problem.detail == "The host's PC runs no item tools."


def test_an_item_keeps_the_cause_of_its_failure() -> None:
    """What the reduced shape lost: the details, such as when a usage limit resets."""
    whole = {
        "code": "agent_failed",
        "title": "Agent failed",
        "status": 502,
        "detail": "The agent reached a usage limit.",
        "details": _RESETS,
        "step_key": "annotate",
    }
    item = StoredItem.from_document(_item(0, whole, []))

    assert item.problem is not None
    assert item.problem.details == _RESETS
    assert item.to_document()["problem"] == whole


# What a child Thread's failure becomes


def test_a_step_whose_turn_handed_in_no_required_output_fails_with_output_missing() -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate", required=True))

    observed = observe_child(
        fold_path(log.entries, OUTLINE, first_own_number=1), OUTLINE, NO_PERSON_INPUTS, log.entries
    )

    assert observed.status is ChildStatus.FAILED
    assert observed.problem is not None
    assert (observed.problem.code, observed.problem.step_key) == ("output_missing", "annotate")


def test_a_later_turn_of_the_step_replaces_an_earlier_failure() -> None:
    """The item says why the step's last attempt failed, not an earlier one."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    first, second = TurnId.generate(), TurnId.generate()
    log.finished(first, log.requested(first, step_key="annotate"), outcome=TurnOutcome.FAILED)
    log.finished(second, log.requested(second, step_key="annotate", required=True))

    observed = observe_child(
        fold_path(log.entries, OUTLINE, first_own_number=1), OUTLINE, NO_PERSON_INPUTS, log.entries
    )

    assert observed.problem is not None
    assert observed.problem.code == "output_missing"


# The upgrade, on a disposable database with fictional records of every old shape


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_upgrade_rewrites_every_reduced_shape_once(tmp_path: Path) -> None:
    whole_item = _item(
        3,
        {
            "code": "agent_failed",
            "title": "Agent failed",
            "status": 502,
            "detail": "Already whole.",
            "details": _RESETS,
            "step_key": "annotate",
        },
        [],
    )
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        items = connection.document_collection(ITEMS_COLLECTION_NAME)
        chunks = connection.document_collection(CHUNKS_COLLECTION_NAME)
        rebuilds = connection.document_collection(MAINTAINED_REBUILDS_COLLECTION_NAME)
        await items.insert_many(
            [
                _item(0, _reduced("turn_failed"), [_attempt(_reduced("step_failed"))]),
                _item(1, _reduced("fictional_retired_code"), []),
                _item(2, None, [_attempt(_reduced("fictional_retired_code"))]),
                whole_item,
            ]
        )
        await chunks.insert_one(_chunk(_reduced("change_set_merge_conflict", None)))
        await rebuilds.insert_many(
            [
                _rebuild("cs:1", {"code": "output_invalid", "message": "No artifact."}),
                _rebuild("cs:2", None),
            ]
        )
        upgrade = ProblemsKeptWholeUpgrade(connection)

        report = await upgrade.run()

        assert (report.items, report.chunks, report.rebuilds) == (3, 1, 1)
        assert report.unclassified == {"fictional_retired_code": 2}
        first = await items.find_one({"_id": f"{_BATCH}#0"})
        assert _problem_of(first) == {
            "code": "agent_failed",
            "title": "Agent failed",
            "status": 502,
            "detail": "A fictional failure.",
            "details": {},
            "step_key": "annotate",
        }
        assert first is not None
        assert StoredItem.from_document(first).earlier_attempts[0].problem == ItemProblem(
            code="output_missing",
            title="Output missing",
            status=422,
            detail="A fictional failure.",
            details={},
            step_key="annotate",
        )
        retired = await items.find_one({"_id": f"{_BATCH}#1"})
        assert _problem_of(retired)["details"] == {"former_code": "fictional_retired_code"}
        assert await items.find_one({"_id": f"{_BATCH}#3"}) == whole_item
        assert "step_key" not in _problem_of(await chunks.find_one({"_id": f"{_BATCH}#1"}))
        assert _problem_of(await rebuilds.find_one({"_id": "cs:1"})) == {
            "code": "output_invalid",
            "title": "Invalid output",
            "status": 422,
            "detail": "No artifact.",
            "details": {},
        }

        again = await upgrade.run()

        assert again.nothing_to_upgrade
        assert again.unclassified == {}


_WHOLE_ATTEMPT: Final = {
    "code": "agent_failed",
    "title": "Agent failed",
    "status": 502,
    "detail": "Already whole.",
    "details": _RESETS,
    "step_key": "annotate",
}


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_upgrade_rewrites_only_the_reduced_attempts_among_whole_and_empty_ones(
    tmp_path: Path,
) -> None:
    empty: dict[str, object] = {
        "attempt": 3,
        "thread_id": None,
        "state": "cancelled",
        "problem": None,
    }
    mixed = _item(0, None, [_attempt(_reduced("turn_failed")), _attempt(_WHOLE_ATTEMPT), empty])
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        items = connection.document_collection(ITEMS_COLLECTION_NAME)
        await items.insert_one(mixed)

        await ProblemsKeptWholeUpgrade(connection).run()

        upgraded = await items.find_one({"_id": f"{_BATCH}#0"})
        assert upgraded is not None
        attempts = upgraded["earlier_attempts"]
        assert isinstance(attempts, list)
        assert at(attempts[0], "problem", "code") == "agent_failed"
        assert at(attempts[0], "problem", "title") == "Agent failed"
        assert attempts[1:] == [_attempt(_WHOLE_ATTEMPT), empty]


class _RacingConnection:
    """The test's database, where a retry writes the item between the upgrade's read and its
    first write: the server takes requests while startup's upgrade runs (`application.py`,
    `run_threads_in_background` waits one interval before `recover`)."""

    def __init__(self, connection: DatabaseConnection, race: Document) -> None:
        self._connection = connection
        self._race: Document | None = race

    def document_collection(self, name: str) -> object:
        collection = self._connection.document_collection(name)
        if name != ITEMS_COLLECTION_NAME:
            return collection
        racing = self

        class _Racing:
            def __getattr__(self, attribute: str) -> object:
                return getattr(collection, attribute)

            async def update_one(self, query: Document, update: Document) -> object:
                if racing._race is not None:
                    race, racing._race = racing._race, None
                    await collection.update_one({"_id": query["_id"]}, race)
                return await collection.update_one(query, update)

        return _Racing()


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_retry_written_while_the_upgrade_runs_survives_it(tmp_path: Path) -> None:
    """The upgrade writes only over the values it read; a retry's newer attempts stay, and
    the next start upgrades what stayed reduced."""
    retried = [_attempt(_reduced("turn_failed")), _attempt(_WHOLE_ATTEMPT)]
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        items = connection.document_collection(ITEMS_COLLECTION_NAME)
        await items.insert_one(_item(0, _reduced("turn_failed"), [_attempt(_reduced("x"))]))
        race: Document = {"$set": {"earlier_attempts": retried, "attempt": 3}}

        await ProblemsKeptWholeUpgrade(_RacingConnection(connection, race)).run()  # type: ignore[arg-type]

        raced = await items.find_one({"_id": f"{_BATCH}#0"})
        assert raced is not None
        assert raced["attempt"] == 3
        assert at(raced["earlier_attempts"], 1) == _attempt(_WHOLE_ATTEMPT)
        assert "title" not in _problem_of(raced), "not written over values it did not read"

        await ProblemsKeptWholeUpgrade(connection).run()

        upgraded = await items.find_one({"_id": f"{_BATCH}#0"})
        assert upgraded is not None
        assert _problem_of(upgraded)["code"] == "agent_failed"
        assert at(upgraded["earlier_attempts"], 0, "problem", "code") == "agent_failed"
        assert at(upgraded["earlier_attempts"], 1) == _attempt(_WHOLE_ATTEMPT)
