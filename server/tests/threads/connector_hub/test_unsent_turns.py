"""A turn that can't be sent ends failed with its problem, and one Run's failure holds up neither
the sweep nor the rest of the server's background work (threads.md T-11). Fictional data only."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest

from dmw.api import application
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import ThreadsModule, TurnOutcome, TurnState
from dmw.threads.batches.services.scheduler import BatchScheduler
from dmw.threads.connector_hub.dispatch import TurnSender
from dmw.threads.connector_hub.transport import CloseCode
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from dmw.threads.services.thread_actions.review_outcomes import ReviewOutcomes
from dmw.threads.services.turns.runner import Runner
from tests.support import at
from tests.threads.batch_support import planned_batch, started_turns
from tests.threads.fictional_threads import capability_report
from tests.threads.frozen_scopes.test_source_inputs import _scope_thread
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS
from tests.threads.services.thread_actions.test_offline_save import _left_live
from tests.threads.services.tool_turns.test_builtin_claims import (
    _lease,
    _merge_turns,
    _stalled_merge,
)
from tests.threads.tool_run_support import run_finished, run_of
from tests.threads.waiting import turn_in_state, wait_until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence
    from pathlib import Path

    from pydantic import JsonValue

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


async def _offered_again(world: World) -> None:
    world.threads.file_sets._known.clear()  # noqa: SLF001 - as after a restart
    world.clock.advance(world.threads.connector_hub.policy.dispatch_timeout)
    await world.threads.maintenance.sweep()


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
        stored = await _manifest(world, thread_id)
        whole = stored.read_bytes()
        stored.write_bytes(b"no manifest")
        await _offered_again(world)
        stored.write_bytes(whole)
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await socket.wait_for("turn.start")  # a reconnect waits for no pause
        stored.unlink()
        await _offered_again(world)
        await _assert_failed_once(world, thread_id)
        assert len(socket.of_type("turn.start")) == 1


def _hello(*, running: Sequence[str] = (), pending: Sequence[str] = ()) -> dict[str, JsonValue]:
    return {
        "report": capability_report(),
        "running_turns": [{"turn_id": turn_id, "state": "running"} for turn_id in running],
        "live_agent_sessions": [],
        "pending_result_turn_ids": list(pending),
    }


async def test_a_hello_that_fails_ends_the_connection_and_the_next_one_is_taken(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its `turn.accepted` was lost, and storing the hello's report fails: the PC gets no ack and
    comes back, and the turn it names as running is known to run meanwhile."""
    thread_id = (await _scope_thread(world)).thread.thread_id
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
    unavailable = DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Fictional outage.")
    reports = type(world.threads.storage.reports)
    async with connected(world, features=[TOOL_RUNS], hello=False) as returned:
        with monkeypatch.context() as patch:
            patch.setattr(reports, "store", AsyncMock(side_effect=unavailable))
            returned.push("connector.hello", _hello(running=[turn_id]))

            async def closed() -> CloseCode | None:
                return returned.closed_with

            assert await wait_until(closed, "the connection to close") is CloseCode.SERVER_ERROR
        assert returned.of_type("connector.hello.ack") == []
        record = await world.threads.storage.turns.find(TurnId.parse(turn_id))
    assert record is not None
    assert record.state is TurnState.RUNNING
    async with connected(world, features=[TOOL_RUNS], hello=False) as again:
        again.push("connector.hello", _hello(running=[turn_id]))
        await again.wait_for("connector.hello.ack")


async def test_a_turn_a_returned_pc_holds_waits_for_its_result(world: World) -> None:
    """Spec: T-11: a sent turn is offered again only once its PC's hello came without naming it.
    A PC that says no hello in time is offered it all the same."""
    thread_id = (await _scope_thread(world)).thread.thread_id
    timeout = world.threads.connector_hub.policy.dispatch_timeout
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
    turn_id = str(at(start, "turn_id"))
    async with connected(world, features=[TOOL_RUNS], hello=False) as silent:
        await _offered_again(world)
        assert len(silent.of_type("turn.start")) == 1
    (await _manifest(world, thread_id)).unlink()  # from now on an offer ends the turn
    world.threads.file_sets._known.clear()  # noqa: SLF001 - as after a restart
    world.clock.advance(timeout)
    async with connected(world, features=[TOOL_RUNS], hello=False) as returned:
        await world.threads.maintenance.sweep()
        await turn_in_state(world, turn_id, TurnState.DISPATCHED)
        returned.push("connector.hello", _hello(pending=[turn_id]))
        await returned.wait_for("connector.hello.ack")
        await _offered_again(world)
        returned.push("turn.finished", run_finished(start, {"expanded": []}))
        await returned.wait_for("turn.finished.ack")
    await turn_in_state(world, turn_id, TurnState.COMPLETED)


@pytest.mark.parametrize("taken", [True, False], ids=["taken", "unanswered"])
@pytest.mark.parametrize("cause", ["switched-off", "older-connector"])
async def test_a_refusal_ends_only_a_turn_its_pc_has_not_taken(
    world: World, cause: str, *, taken: bool
) -> None:
    """A resend refused: a turn the PC took meanwhile runs on; one it never answered ends, is
    cancelled there in case it runs, and its Run goes on."""
    thread_id = (await _scope_thread(world)).thread.thread_id
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        turn_id = str(at(start, "turn_id"))
        sent = await turn_in_state(world, turn_id, TurnState.DISPATCHED)
        if taken:
            socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
            await turn_in_state(world, turn_id, TurnState.RUNNING)
        connection = world.threads.connector_hub.connection(world.connector_id)
        assert connection is not None
        if cause == "switched-off":
            tool_id = VersionRef.parse(run_of(start).tool.ref).item_id
            world.identity.switched_off[world.connector_id] = frozenset({tool_id})
        else:
            connection = replace(connection, features=frozenset())

        await world.threads.maintenance._parts.sender.offer(connection, sent)  # noqa: SLF001
        await turn_in_state(world, turn_id, TurnState.RUNNING if taken else TurnState.FAILED)
        assert len(await _payloads(world, thread_id, ToolTurnFinishedPayload)) == (not taken)
        assert len(socket.of_type("turn.cancel")) == (not taken)
    record = await world.threads.storage.threads.find(thread_id)
    assert record is not None
    assert (record.open_turn_id is None) is not taken


@pytest.mark.parametrize("failing", range(3))
async def test_a_start_goes_on_past_a_step_every_round_repeats(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failing: int
) -> None:
    """Spec: the take-over, the outcomes and the batches run again in every round, so one that
    fails at the start is logged, once, and the start ends."""
    order: list[int] = []

    def step(number: int) -> Callable[[object], Awaitable[None]]:
        async def run(_owner: object) -> None:
            order.append(number)
            if number == failing:
                raise RuntimeError

        return run

    monkeypatch.setattr(Runner, "take_over_server_turns", step(0))
    monkeypatch.setattr(ReviewOutcomes, "sweep", step(1))
    monkeypatch.setattr(BatchScheduler, "sweep", step(2))
    await world.restarted().recover()
    assert order == [0, 1, 2]
    names = ("Taking over built-in turns", "Delivering review outcomes", "The batches' round")
    logged = [record.message for record in caplog.records if "at the start" in record.message]
    assert logged == [f"{names[failing]} at the start failed unexpectedly"]


async def test_a_turn_whose_send_failed_goes_out_after_a_pause(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread_id = await _queued_run(world, monkeypatch)
        stored = await _manifest(world, thread_id)
        whole = stored.read_bytes()
        stored.write_bytes(b"no manifest")
        await world.threads.maintenance.sweep()
        stored.write_bytes(whole)
        await world.threads.maintenance.sweep()
        assert socket.of_type("turn.start") == []
        world.clock.advance(world.threads.connector_hub.policy.busy_retry_after)
        await world.threads.maintenance.sweep()
        assert len(socket.of_type("turn.start")) == 1


async def test_the_start_recovers_the_other_runs_past_one_whose_log_cannot_be_read(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: T-11: every open Run is taken up again after a start; one that can't be read is
    logged, and the start goes on."""
    broken, *others = await _left_live(world, "first", "second", "third")
    entries = world.connection.document_collection(ENTRIES_COLLECTION_NAME)
    await entries.update_one({"thread_id": broken.value}, {"$set": {"payload": {"kind": "none"}}})
    taken_up: set[ThreadId] = set()

    async def noted(_runner: Runner, thread_id: ThreadId) -> None:
        taken_up.add(thread_id)

    restarted = world.restarted()
    monkeypatch.setattr(Runner, "advance", noted)
    await restarted.recover()
    await restarted.wakes.settled()
    assert taken_up >= set(others)


@pytest.mark.parametrize(
    ("manifest", "state"),
    [(None, TurnState.FAILED), (b"no manifest", TurnState.QUEUED)],
    ids=["failed", "tried-again"],
)
async def test_the_background_round_does_its_other_work_past_one_runs_failure(
    world: World, monkeypatch: pytest.MonkeyPatch, manifest: bytes | None, state: TurnState
) -> None:
    """One Run's turn can't be sent, for good or for a reason DMW doesn't know, and one step fails:
    a built-in turn whose lease ran out is still taken over, a waiting batch's item started."""
    merging, *_ = await _stalled_merge(world, monkeypatch)
    (merge,) = await _merge_turns(world, merging)
    async with connected(world, features=[TOOL_RUNS]):
        pass  # the connector reports once, then goes away, so the batch waits for it
    corpus = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    batch = await planned_batch(world, corpus, concurrency=1)
    await world.threads.batches.controls.start(batch.batch_id, world.host)
    monkeypatch.setattr(application, "MAINTENANCE_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(ThreadsModule, "recover", AsyncMock())
    failing = AsyncMock(side_effect=RuntimeError, __qualname__="sweep")
    monkeypatch.setattr(ReviewOutcomes, "sweep", failing)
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
