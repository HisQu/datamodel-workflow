"""Spec: the turn-status design Johannes accepted on 1 Nov (docs/sources/
johannes-intent-2026-10-26.md, about 23:15: "Yes, with all three defaults"): turn records get
shape 2, upgraded once at startup (S1-S8); a final record that a stop left without its entry's
number gets it from its entry; one with neither an entry nor a kept result is reported and
left alone, never given a result (Q-4); recovery reads only unfinished records, by a partial
index. The server database is permanent, so every older record reads as it is until then.
Fictional data only."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from pymongo import MongoClient

from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
from dmw.threads import TurnState
from dmw.threads.domain.tool_turn_entries import ToolRunOutcome
from dmw.threads.persistence.turns import TURNS_COLLECTION_NAME
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.services.turns.turn_results import EMPTY_USAGE, turn_finished_key
from tests.mongo_databases import disposable_mongo_url
from tests.support import at
from tests.threads.connector_hub.test_agent_slot_wait import _ask, _free_thread, _run
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    import uuid

    from dmw.kernel.persistence.documents import Document
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_SHAPE_2_FIELDS = ("turn_record_version", "revision", "completion", "last_start")
"""What a turn record gained with shape 2: one written before 1 Nov has none of them."""


async def _answered_and_queued(world: World) -> tuple[TurnId, TurnId]:
    """A Thread's first turn, answered; its second, queued while its PC is offline."""
    thread_id = await _free_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _ask(world, thread_id, "Who held the fictional benefice?", "shape-ask-1")
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        await _run(socket, start)
    await _ask(world, thread_id, "And before him?", "shape-ask-2")
    (queued,) = await world.threads.storage.turns.list_of_thread(thread_id, [TurnState.QUEUED])
    return TurnId.parse(str(at(start, "turn_id"))), queued.turn_id


async def _stored(world: World, turn_id: TurnId) -> Document:
    found = await world.connection.document_collection(TURNS_COLLECTION_NAME).find_one(
        {"_id": turn_id.value}
    )
    assert found is not None
    return found


async def _as_before_shape_2(world: World, turn_id: TurnId, changes: Document) -> None:
    await world.connection.document_collection(TURNS_COLLECTION_NAME).update_one(
        {"_id": turn_id.value},
        {"$unset": dict.fromkeys(_SHAPE_2_FIELDS, ""), **({"$set": changes} if changes else {})},
    )


async def test_startup_writes_every_older_turn_record_in_shape_2_and_counts_them(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    answered, queued = await _answered_and_queued(world)
    for turn_id in (answered, queued):
        await _as_before_shape_2(world, turn_id, {})
    older = await world.threads.storage.turns.find(queued)
    assert older is not None
    assert older.state is TurnState.QUEUED, "it reads as it is until startup"

    with caplog.at_level(logging.INFO):
        await world.restarted().recover()

    assert "2 turn records written in shape 2" in caplog.messages
    for turn_id in (answered, queued):
        stored = await _stored(world, turn_id)
        assert stored["turn_record_version"] == 2
        assert isinstance(stored["revision"], int)
        assert "recorded_run" not in stored
    still = await world.threads.storage.turns.find(queued)
    assert still is not None
    assert still.state is TurnState.QUEUED


async def test_startup_notes_a_lost_entry_number_and_reports_a_result_it_cannot_find(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    """Inherited P2 (S5): a stop between the final state and its entry's number. Q-4: a final
    record with no entry and no kept result is served on as it is, and reported."""
    answered, queued = await _answered_and_queued(world)
    entry = (await _stored(world, answered))["finished_entry"]
    await _as_before_shape_2(world, answered, {"finished_entry": None})
    await _as_before_shape_2(world, queued, {"state": TurnState.CANCELLED.value})

    with caplog.at_level(logging.INFO):
        await world.restarted().recover()

    noted = await world.threads.storage.turns.find(answered)
    assert noted is not None
    assert (noted.state, noted.finished_entry) == (TurnState.COMPLETED, entry)
    left = await world.threads.storage.turns.find(queued)
    assert left is not None
    assert (left.state, left.finished_entry, left.completion) == (TurnState.CANCELLED, None, None)
    stored = await world.threads.storage.entries.find_by_key(
        left.thread_id, turn_finished_key(queued)
    )
    assert stored is None, "no result is invented"
    assert any(str(queued) in message for message in caplog.messages)


_NOW = datetime(2026, 11, 1, 22, 0, tzinfo=UTC)


def _shape_1_built_in(
    turn_id: uuid.UUID, state: TurnState, lease_token: int | None, run: Document | None
) -> Document:
    now = _NOW
    return {
        "_id": turn_id,
        "thread_id": ThreadId.generate().value,
        "project_id": ProjectId.generate().value,
        "request_entry": 3,
        "host": UserId.generate().value,
        "state": state.value,
        "attempt": 1,
        "connector_id": None,
        "session_key": None,
        "session_mode": None,
        "runs_on_server": True,
        "created_at": now,
        "dispatched_at": now,
        "accepted_at": None,
        "finished_entry": None,
        "cancel_reason": None,
        "updated_at": now,
        "lease_token": lease_token,
        "lease_expires_at": None,
        "recorded_run": run,
        "awaiting_approval": False,
        "pending_approval": None,
        "waiting_for_slot_since": None,
    }


async def test_the_upgrade_keeps_a_tool_result_and_gives_every_old_claim_a_lease(
    world: World,
) -> None:
    """S3: a kept tool result becomes the record's kept result. S8: a built-in turn claimed
    without a lease (before 27 Oct) gets one that ran out, so a sweep takes it over; a null
    lease is never a claim."""
    run = ToolRunOutcome(
        outcome=TurnOutcome.COMPLETED,
        outputs={},
        runtime=None,
        memoized=False,
        usage=EMPTY_USAGE,
        provider_contact=ProviderContact.NONE,
        problem=None,
        connector_id=None,
        started_at=None,
        finished_at=None,
        reported_by="server",
        input_files={},
    )
    collection = world.connection.document_collection(TURNS_COLLECTION_NAME)
    kept, unleased = TurnId.generate(), TurnId.generate()
    for document in (
        _shape_1_built_in(kept.value, TurnState.DISPATCHED, 5, run.model_dump(mode="json")),
        _shape_1_built_in(unleased.value, TurnState.CANCELLING, None, None),
    ):
        await collection.insert_one(document)
    turns = world.threads.storage.turns

    upgrade = await turns.upgrade()

    assert (upgrade.upgraded, upgrade.leases) == (2, 2)
    upgraded = await turns.find(kept)
    assert upgraded is not None
    assert upgraded.completion == run
    assert "recorded_run" not in await _stored(world, kept)
    claimed = await turns.find(unleased)
    assert claimed is not None
    assert claimed.lease_token is not None
    assert claimed.lease_expires_at == _NOW
    expired = await turns.expired_claims(_NOW + timedelta(seconds=1))
    assert [turn.turn_id for turn in expired] == [claimed.turn_id], "a kept result is delivered"
    assert (await turns.upgrade()).upgraded == 0, "once"


async def test_recovery_reads_unfinished_turns_by_their_partial_index(world: World) -> None:
    await world.threads.storage.ensure_ready()
    with MongoClient[dict[str, object]](disposable_mongo_url()) as client:
        turns = client[world.dmw_settings.mongo.database_name][TURNS_COLLECTION_NAME]
        indexes = {index["name"]: index for index in turns.list_indexes()}
        plan = (
            turns.find({"finished_entry": {"$type": "null"}})
            .sort([("created_at", 1), ("_id", 1)])
            .explain()
        )
    assert indexes["unfinished_turns"]["partialFilterExpression"] == {
        "finished_entry": {"$type": "null"}
    }
    assert "unfinished_turns" in _index_names(plan["queryPlanner"])


def _index_names(plan: object) -> set[str]:
    """Every index a query plan's stages name."""
    if isinstance(plan, list):
        return {name for stage in plan for name in _index_names(stage)}
    if not isinstance(plan, dict):
        return set()
    named = {plan["indexName"]} if isinstance(plan.get("indexName"), str) else set()
    return named | {name for value in plan.values() for name in _index_names(value)}
