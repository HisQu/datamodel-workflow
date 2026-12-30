"""A turn that can't be sent ends failed with its problem, and one Run's failure holds up neither
the sweep nor the rest of the server's background work (threads.md T-11). Fictional data only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest

from dmw.api import application
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads import ThreadsModule, TurnOutcome, TurnState
from dmw.threads.connector_hub.dispatch import TurnSender
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from tests.threads.batch_support import planned_batch, started_turns
from tests.threads.frozen_scopes.test_source_inputs import _scope_thread
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS
from tests.threads.services.tool_turns.test_builtin_claims import (
    _lease,
    _merge_turns,
    _stalled_merge,
)
from tests.threads.waiting import turn_in_state

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.ids import ThreadId
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _payloads[PayloadT](
    world: World, thread_id: ThreadId, kind: type[PayloadT]
) -> list[PayloadT]:
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    return [entry.payload for entry in entries if isinstance(entry.payload, kind)]


async def _manifest(world: World, thread_id: ThreadId) -> Path:
    """The stored manifest of the scope the Run's tool turn froze."""
    (request,) = await _payloads(world, thread_id, ToolTurnRequestedPayload)
    scope = request.run.inputs["units"].value
    assert isinstance(scope, dict)
    digest = str(scope["scope_digest"]).removeprefix("sha256:")
    return world.threads.source_inputs.manifest_directory / f"{digest}.sqlite"


async def _queued_run(world: World, monkeypatch: pytest.MonkeyPatch) -> ThreadId:
    """A live Run whose tool turn, reading a frozen scope, waits to be sent."""
    thread_id = (await _scope_thread(world)).thread.thread_id
    with monkeypatch.context() as patch:
        patch.setattr(TurnSender, "dispatch_thread", AsyncMock())
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.wakes.settled()
    return thread_id


async def _assert_failed_once(world: World, thread_id: ThreadId) -> None:
    (finished,) = await _payloads(world, thread_id, ToolTurnFinishedPayload)
    assert finished.outcome is TurnOutcome.FAILED
    assert finished.problem is not None
    assert finished.problem.code == "resource_not_found"
    assert len(await _payloads(world, thread_id, ToolTurnRequestedPayload)) == 1
    record = await world.threads.storage.threads.find(thread_id)
    assert record is not None
    assert record.open_turn_id is None, "the Runs list no longer shows the turn as open"


async def test_a_turn_that_cannot_be_sent_ends_failed_and_is_not_sent_again(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread_id = await _queued_run(world, monkeypatch)
        (await _manifest(world, thread_id)).unlink()

        await world.threads.runner.advance(thread_id)
        await _assert_failed_once(world, thread_id)
        await world.threads.maintenance.sweep()
        await _assert_failed_once(world, thread_id)
        assert socket.of_type("turn.start") == []


async def test_a_turn_that_cannot_be_sent_again_ends_failed(world: World) -> None:
    thread_id = (await _scope_thread(world)).thread.thread_id
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")  # never answered, so it is offered again
        (await _manifest(world, thread_id)).unlink()
        world.threads.file_sets._known.clear()  # noqa: SLF001 - as after a restart
        world.clock.advance(world.threads.connector_hub.policy.dispatch_timeout)

        await world.threads.maintenance.sweep()
        await _assert_failed_once(world, thread_id)
        assert len(socket.of_type("turn.start")) == 1


@pytest.mark.parametrize(
    ("manifest", "state"),
    [(None, TurnState.FAILED), (b"no manifest", TurnState.QUEUED)],
    ids=["failed", "tried-again"],
)
async def test_the_background_round_does_its_other_work_past_one_runs_failure(
    world: World, monkeypatch: pytest.MonkeyPatch, manifest: bytes | None, state: TurnState
) -> None:
    """One Run's turn can't be sent, for good or for a reason DMW doesn't know: the round still
    takes over a built-in turn whose lease ran out and starts a waiting batch's next item."""
    merging, *_ = await _stalled_merge(world, monkeypatch)
    (merge,) = await _merge_turns(world, merging)
    async with connected(world, features=[TOOL_RUNS]):
        pass  # the connector reports once, then goes away, so the batch waits for it
    corpus = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    batch = await planned_batch(world, corpus, concurrency=1)
    await world.threads.batches.controls.start(batch.batch_id, world.host)
    monkeypatch.setattr(application, "MAINTENANCE_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(ThreadsModule, "recover", AsyncMock())
    knowledge = SimpleNamespace(recover=AsyncMock())

    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread_id = await _queued_run(world, monkeypatch)
        stored = await _manifest(world, thread_id)
        stored.unlink()
        if manifest is not None:
            stored.write_bytes(manifest)
        world.clock.advance(_lease(world) + timedelta(seconds=1))
        stop = asyncio.Event()
        rounds = asyncio.create_task(
            application.run_threads_in_background(world.threads, knowledge, stop)  # type: ignore[arg-type]
        )
        try:
            await turn_in_state(world, merge.turn_id, TurnState.COMPLETED)
            assert socket.closed_with is None, "the round waited until the PC went away"
            await socket.wait_for("turn.start")
        finally:
            stop.set()
            await rounds

    (start,) = started_turns(socket)
    assert start["thread_id"] != str(thread_id), "the batch's item, not the Run that can't be sent"
    (turn,) = await world.threads.storage.turns.list_of_thread(thread_id, list(TurnState))
    assert turn.state is state
