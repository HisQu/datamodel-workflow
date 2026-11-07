"""Batch runs with a disposable MongoDB and a fake connector (FR-WF-5, C-3): the
concurrency limit, a server restart mid-batch, an offline connector, a failed item and
its retry, chunked change sets, and human steps. Every check that matters for money is
"no turn is requested or sent twice". Fictional register entries only."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.ids import ThreadId
from dmw.threads import AgentSetupKind
from dmw.threads.batches import (
    BatchItemKey,
    BatchItemState,
    BatchState,
    ChunkState,
    HumanStepHandling,
    PauseReason,
)
from dmw.threads.batches.domain.states import BatchItemEvent
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from tests.threads.batch_support import (
    annotate_and_finish,
    chunked,
    content_annotation_workflow,
    finish,
    planned_batch,
    settle,
    started_turn_ids,
    started_turns,
    turn_requests,
    with_entries,
)
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.kernel.ids import BatchId
    from dmw.threads import ThreadsModule
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _state(threads: ThreadsModule, batch_id: BatchId) -> BatchState:
    return (await threads.batches.reads.batch(batch_id)).state


async def _one_request_per_child(threads: ThreadsModule, batch_id: BatchId) -> list[str]:
    """Every child Thread of every attempt asked for its step exactly once; the turn IDs."""
    turn_ids: list[str] = []
    for item in await threads.batches.storage.items.all_of(batch_id):
        thread_ids = [attempt.thread_id for attempt in item.earlier_attempts]
        thread_ids.append(item.thread_id.value if item.thread_id is not None else None)
        for thread_id in filter(None, thread_ids):
            path = (await threads.runner.load(ThreadId(thread_id))).path
            requests = turn_requests(list(path))
            assert [request.step_key for request in requests] == ["annotate"], item.key
            turn_ids.extend(request.turn_id for request in requests)
    assert len(turn_ids) == len(set(turn_ids))
    return turn_ids


async def test_at_most_concurrency_items_run_and_a_finished_one_frees_a_slot(
    world: World,
) -> None:
    version = await with_entries(world, 3)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=2)
        assert batch.state is BatchState.PLANNED
        assert batch.unit_count == 4
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        await settle(world, socket)
        assert len(started_turn_ids(socket)) == 2, "the third waits for a slot"
        view = await world.threads.batches.reads.view(batch.batch_id)
        assert view.progress.counts.of(BatchItemState.RUNNING) == 2
        assert view.progress.counts.of(BatchItemState.PENDING) == 2

        first, second = started_turn_ids(socket)
        await finish(socket, first)
        await socket.wait_for("turn.start", count=3)
        await settle(world, socket)
        assert len(started_turn_ids(socket)) == 3
        for turn_id in started_turn_ids(socket)[1:]:
            await finish(socket, turn_id)
        await socket.wait_for("turn.start", count=4)
        await finish(socket, started_turn_ids(socket)[3])
        await settle(world, socket)

    assert await _state(world.threads, batch.batch_id) is BatchState.COMPLETED
    view = await world.threads.batches.reads.view(batch.batch_id)
    assert view.progress.counts.of(BatchItemState.DONE) == 4
    assert view.progress.usage.turns == 4
    assert view.progress.usage.input_tokens == 4 * 120
    assert sorted(await _one_request_per_child(world.threads, batch.batch_id)) == sorted(
        started_turn_ids(socket)
    )
    assert second in started_turn_ids(socket)


async def test_every_child_turn_asks_for_dmw_only_though_the_host_extends(world: World) -> None:
    """Batch runs compare across people and PCs (agent-profiles.md AP-6): each child's turn
    asks the connector for DMW only, while the host's own Thread settings say `extend`."""
    version = await with_entries(world, 1)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=2)
        assert batch.thread_settings.agent_setup is AgentSetupKind.EXTEND
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        await settle(world, socket)
        assert [turn["agent_setup"] for turn in started_turns(socket)] == ["dmw_only", "dmw_only"]
        for turn_id in started_turn_ids(socket):
            await finish(socket, turn_id)
        await settle(world, socket)


async def test_a_server_restart_mid_batch_repeats_no_turn(world: World) -> None:
    version = await with_entries(world, 3)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=2)
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        await finish(socket, started_turn_ids(socket)[0])
        await socket.wait_for("turn.start", count=3)
        running = started_turn_ids(socket)[1:]
        for turn_id in running:
            socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        await settle(world, socket)
    sent_before = started_turn_ids(socket)

    # The server stops and starts again; the connector kept running its two turns.
    restarted = world.restarted()
    await restarted.recover()
    world.threads = restarted
    assert await _state(restarted, batch.batch_id) is BatchState.PAUSED, "offline after a restart"
    async with connected(
        world, running_turns=[{"turn_id": turn_id, "state": "running"} for turn_id in running]
    ) as socket:
        await restarted.batches.scheduler.sweep()
        assert await _state(restarted, batch.batch_id) is BatchState.RUNNING
        for turn_id in running:
            await finish(socket, turn_id)
        await socket.wait_for("turn.start", count=1)
        await finish(socket, started_turn_ids(socket)[0])
        await settle(world, socket)
    sent_after = started_turn_ids(socket)

    assert not set(sent_before) & set(sent_after), "no turn was sent again after the restart"
    assert await _state(restarted, batch.batch_id) is BatchState.COMPLETED
    requested = await _one_request_per_child(restarted, batch.batch_id)
    assert sorted(requested) == sorted(sent_before + sent_after)
    for item in await restarted.batches.storage.items.all_of(batch.batch_id):
        assert (item.state, item.attempt, item.earlier_attempts) == (BatchItemState.DONE, 1, ())


async def test_a_start_cut_off_before_its_thread_is_linked_makes_one_thread(
    world: World,
) -> None:
    async with connected(world):
        pass  # The connector reports once, then goes away.
    batch = await planned_batch(world, await with_entries(world, 1), concurrency=1)
    batches = world.threads.batches
    await batches.controls.start(batch.batch_id, world.host)
    assert await _state(world.threads, batch.batch_id) is BatchState.PAUSED, "no connector yet"
    # As if the server stopped right after moving item 0 to running.
    pending = await batches.storage.items.find(BatchItemKey(batch_id=batch.batch_id, index=0))
    assert pending is not None
    running = await batches.storage.items.transition(
        pending, BatchItemEvent.START, now=world.clock.now()
    )
    assert running is not None
    assert running.thread_id is None

    await batches.scheduler.sweep()
    await batches.scheduler.sweep()
    linked = await batches.storage.items.find(running.key)
    assert linked is not None
    assert linked.thread_id is not None
    key = running.attempt_key.thread_creation_key
    found = await world.threads.storage.threads.find_by_creation_key(world.host, key)
    assert found is not None
    assert found.thread_id == linked.thread_id
    # A stale task that still holds the unlinked record starts nothing new.
    current = await batches.reads.batch(batch.batch_id)
    await batches.scheduler._items.ensure_running(current, running)  # noqa: SLF001
    again = await world.threads.storage.threads.find_by_creation_key(world.host, key)
    assert again is not None
    assert again.thread_id == linked.thread_id


async def test_an_offline_connector_pauses_the_batch_and_its_return_resumes_it(
    world: World,
) -> None:
    version = await with_entries(world, 2)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=1)
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=1)
        await finish(socket, started_turn_ids(socket)[0])
        await socket.wait_for("turn.start", count=2)
        in_flight = started_turn_ids(socket)[1]
        socket.push("turn.accepted", {"turn_id": in_flight, "attempt": 1})
        await settle(world, socket)
    before = started_turn_ids(socket)

    # The PC sleeps past the host grace: the batch pauses and its live Threads are saved.
    world.clock.advance(timedelta(seconds=61))
    await world.threads.maintenance.sweep()
    await world.threads.batches.scheduler.sweep()
    view = await world.threads.batches.reads.view(batch.batch_id)
    assert (view.batch.state, view.batch.pause_reason) == (
        BatchState.PAUSED,
        PauseReason.CONNECTOR_OFFLINE,
    )
    assert not view.connector_online
    in_flight_item = next(
        item
        for item in await world.threads.batches.storage.items.all_of(batch.batch_id)
        if item.state is BatchItemState.RUNNING
    )
    assert in_flight_item.thread_id is not None
    saved = await world.threads.runner.load(in_flight_item.thread_id)
    assert saved.view.state is ThreadState.SAVED

    # It wakes: the connector delivers the result it kept, and the batch goes on.
    async with connected(
        world, running_turns=[{"turn_id": in_flight, "state": "finishing"}]
    ) as socket:
        await world.threads.batches.scheduler.sweep()
        assert await _state(world.threads, batch.batch_id) is BatchState.RUNNING
        await finish(socket, in_flight)
        await socket.wait_for("turn.start", count=1)
        await finish(socket, started_turn_ids(socket)[0])
        await settle(world, socket)
    after = started_turn_ids(socket)

    assert in_flight not in after, "the turn in flight is never sent again"
    assert await _state(world.threads, batch.batch_id) is BatchState.COMPLETED
    assert sorted(await _one_request_per_child(world.threads, batch.batch_id)) == sorted(
        before + after
    )


async def test_a_failed_item_is_not_repeated_until_it_is_retried_as_a_new_attempt(
    world: World,
) -> None:
    version = await with_entries(world, 1)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=2)
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        done, interrupted = started_turn_ids(socket)
        await finish(socket, done)
        await finish(socket, interrupted, outcome="failed", contact="possible")
        await settle(world, socket)
        assert await _state(world.threads, batch.batch_id) is BatchState.FAILED
        assert len(started_turn_ids(socket)) == 2, "a possibly paid call is not repeated"
        failed = next(
            item
            for item in await world.threads.batches.storage.items.all_of(batch.batch_id)
            if item.state is BatchItemState.FAILED
        )
        assert failed.problem is not None
        assert failed.problem.code == "turn_interrupted"

        retried = await world.threads.batches.controls.retry_item(
            batch.batch_id, failed.key.index, world.host
        )
        assert (retried.attempt, retried.thread_id) == (2, None)
        await socket.wait_for("turn.start", count=3)
        third = started_turns(socket)[2]
        assert third["thread_id"] != str(failed.thread_id), "a new attempt is a new Thread"
        await finish(socket, str(third["turn_id"]))
        await settle(world, socket)

    assert await _state(world.threads, batch.batch_id) is BatchState.COMPLETED
    item = await world.threads.batches.storage.items.find(failed.key)
    assert item is not None
    assert (item.state, item.attempt, len(item.earlier_attempts)) == (BatchItemState.DONE, 2, 1)
    assert item.earlier_attempts[0].problem is not None
    assert item.total_usage.turns == 2, "cost so far counts both paid calls once each"
    assert len(await _one_request_per_child(world.threads, batch.batch_id)) == 3


async def test_chunked_change_sets_group_the_annotations_of_finished_items(
    world: World,
) -> None:
    corpus = await with_entries(world, 3)
    annotating = await content_annotation_workflow(world)
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            concurrency=3,
            scope={"documents": ["2/1", "2/2", "2/3"]},
            workflow_version=annotating,
            change_sets=chunked(2),
        )
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=3)
        for start in started_turns(socket):
            await annotate_and_finish(world, socket, start)
        await settle(world, socket)

    assert await _state(world.threads, batch.batch_id) is BatchState.COMPLETED
    chunks = await world.threads.batches.storage.chunks.of_batch(batch.batch_id)
    assert [(chunk.state, len(chunk.item_indexes)) for chunk in chunks] == [
        (ChunkState.PROPOSED, 2),
        (ChunkState.PROPOSED, 1),
    ]
    listed = await world.content.project_change_sets.list_change_sets(
        world.project_id, state=None, limit=50
    )
    titles = [record.title for record in listed]
    assert not [title for title in titles if title.endswith("from step annotate")], (
        "the child Threads proposed nothing of their own"
    )
    grouped = [record for record in listed if record.title.startswith("Fictional batch:")]
    assert len(grouped) == 2
    assert sorted(len(record.origin.thread_entries) for record in grouped if record.origin) == [
        1,
        2,
    ]


async def test_skipping_for_review_at_the_end_also_skips_an_optional_step_that_waits_to_be_started(
    world: World,
) -> None:
    """F-3: after its human step, a Workflow like *Extraction from the entry text* ends in
    an `on_request` step. Nobody starts it in a batch, so `skip` skips it and the item
    finishes, instead of waiting for a person."""
    corpus = await with_entries(world, 1)
    workflow_version = await content_annotation_workflow(world, review=True, optional_step=True)
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            scope={"documents": ["2/1"]},
            workflow_version=workflow_version,
            human_steps=HumanStepHandling.SKIP,
        )
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start")
        for start in started_turns(socket):
            await annotate_and_finish(world, socket, start)
        await settle(world, socket)

    assert await _state(world.threads, batch.batch_id) is BatchState.COMPLETED
    (item,) = await world.threads.batches.storage.items.all_of(batch.batch_id)
    assert item.state is BatchItemState.DONE
    assert item.thread_id is not None
    skipped = {
        entry.payload.step_key
        for entry in (await world.threads.runner.load(item.thread_id)).path
        if isinstance(entry.payload, WorkflowEventPayload)
        and entry.payload.event is WorkflowEventKind.SKIPPED
    }
    assert skipped == {"review", "annotate_more"}


async def test_human_steps_wait_in_the_queue_or_are_skipped_for_review_at_the_end(
    world: World,
) -> None:
    corpus = await with_entries(world, 1)
    reviewed = await content_annotation_workflow(world, review=True)
    async with connected(world) as socket:
        queued = await planned_batch(
            world,
            corpus,
            scope={"documents": ["2/1"]},
            workflow_version=reviewed,
            client_key="queued",
        )
        skipped = await planned_batch(
            world,
            corpus,
            scope={"documents": ["2/1"]},
            workflow_version=reviewed,
            human_steps=HumanStepHandling.SKIP,
            client_key="skipped",
        )
        for batch in (queued, skipped):
            await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        for start in started_turns(socket):
            await annotate_and_finish(world, socket, start)
        await settle(world, socket)

    assert await _state(world.threads, skipped.batch_id) is BatchState.COMPLETED
    (skipped_item,) = await world.threads.batches.storage.items.all_of(skipped.batch_id)
    assert skipped_item.thread_id is not None
    skipped_path = (await world.threads.runner.load(skipped_item.thread_id)).path
    assert any(
        isinstance(entry.payload, WorkflowEventPayload)
        and entry.payload.event is WorkflowEventKind.SKIPPED
        and entry.payload.step_key == "review"
        for entry in skipped_path
    )

    (waiting,) = await world.threads.batches.storage.items.all_of(queued.batch_id)
    assert waiting.state is BatchItemState.WAITING_FOR_HUMAN
    assert await _state(world.threads, queued.batch_id) is BatchState.RUNNING
    assert waiting.thread_id is not None
    view = (await world.threads.runner.load(waiting.thread_id)).view
    assert view.open_human_step is not None
    await world.threads.conversation.record_human_input(
        waiting.thread_id,
        answers_entry=view.open_human_step.request_entry,
        comment="The fictional marks look right.",
        choice=None,
        result=None,
        client_key="review",
        actor=world.host,
    )
    await settle(world)
    assert await _state(world.threads, queued.batch_id) is BatchState.COMPLETED


async def test_three_failures_in_a_row_pause_the_batch_and_start_nothing_more(
    world: World,
) -> None:
    version = await with_entries(world, 4)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=1)
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        for count in range(1, 4):
            await socket.wait_for("turn.start", count=count)
            await finish(
                socket,
                started_turn_ids(socket)[-1],
                outcome="failed",
                contact="none",
                code="agent_failed",
            )
        await settle(world, socket)
        view = await world.threads.batches.reads.view(batch.batch_id)
        assert (view.batch.state, view.batch.pause_reason) == (
            BatchState.PAUSED,
            PauseReason.REPEATED_FAILURES,
        )
        assert len(started_turn_ids(socket)) == 3, "the other items wait for the starter"
        assert view.progress.counts.of(BatchItemState.PENDING) == 2

        await world.threads.batches.controls.resume(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=4)
        await finish(socket, started_turn_ids(socket)[-1])
        await settle(world, socket)
        resumed = await world.threads.batches.reads.batch(batch.batch_id)
        assert resumed.consecutive_failures == 0, "a done item ends the run of failures"


async def test_a_batch_survives_days_offline_and_repeats_no_paid_call(world: World) -> None:
    """The PC sleeps with a call in flight and comes back two days later with its
    connector restarted: the batch waits paused, the call that may have been paid is never
    sent again, and the rest of the batch goes on."""
    version = await with_entries(world, 2)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=1)
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=1)
        await finish(socket, started_turn_ids(socket)[0])
        await socket.wait_for("turn.start", count=2)
        in_flight = started_turn_ids(socket)[1]
        socket.push("turn.accepted", {"turn_id": in_flight, "attempt": 1})
        await settle(world, socket)
    before = started_turn_ids(socket)

    for _day in range(2):
        world.clock.advance(timedelta(days=1))
        await world.threads.maintenance.sweep()
        await world.threads.batches.scheduler.sweep()
        view = await world.threads.batches.reads.view(batch.batch_id)
        assert (view.batch.state, view.batch.pause_reason) == (
            BatchState.PAUSED,
            PauseReason.CONNECTOR_OFFLINE,
        )
        assert view.batch.consecutive_failures == 0, "a lost PC is no failing step"
    lost = next(
        item
        for item in await world.threads.batches.storage.items.all_of(batch.batch_id)
        if item.state is BatchItemState.FAILED
    )
    assert lost.problem is not None
    assert lost.problem.code == "connector_lost"

    async with connected(world) as socket:  # The connector restarted: its journal is empty.
        await world.threads.batches.scheduler.sweep()
        await socket.wait_for("turn.start", count=1)
        await finish(socket, started_turn_ids(socket)[0])
        await settle(world, socket)
        assert await _state(world.threads, batch.batch_id) is BatchState.FAILED
        await world.threads.batches.controls.retry_item(batch.batch_id, lost.key.index, world.host)
        await socket.wait_for("turn.start", count=2)
        await finish(socket, started_turn_ids(socket)[1])
        await settle(world, socket)
    after = started_turn_ids(socket)

    assert in_flight not in after, "the call that may have been paid is never sent again"
    assert not set(before) & set(after)
    assert await _state(world.threads, batch.batch_id) is BatchState.COMPLETED
    assert sorted(await _one_request_per_child(world.threads, batch.batch_id)) == sorted(
        before + after
    )


class _ExhaustedUntil:
    """A route budget used up until a given time (a day's quota, say)."""

    def __init__(self, until: datetime) -> None:
        self.until = until

    async def next_call_at(
        self, connector_id: object, route: object, now: datetime
    ) -> datetime | None:
        del connector_id, route
        return self.until if now < self.until else None


async def test_a_spent_route_budget_holds_the_batch_and_fails_nothing(world: World) -> None:
    version = await with_entries(world, 1)
    budget = _ExhaustedUntil(world.clock.now() + timedelta(hours=8))
    world.threads.batches.scheduler._budget = budget  # noqa: SLF001 - the route's budget port
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=2)
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await settle(world, socket)
        view = await world.threads.batches.reads.view(batch.batch_id)
        assert (view.batch.state, view.held, view.held_until) == (
            BatchState.RUNNING,
            True,
            budget.until,
        )
        assert not started_turn_ids(socket), "nothing starts on a spent budget"
        assert view.progress.counts.of(BatchItemState.FAILED) == 0

        world.clock.advance(timedelta(hours=8))
        await world.threads.batches.scheduler.sweep()
        await socket.wait_for("turn.start", count=2)
        for turn_id in started_turn_ids(socket):
            await finish(socket, turn_id)
        await settle(world, socket)
    assert await _state(world.threads, batch.batch_id) is BatchState.COMPLETED
