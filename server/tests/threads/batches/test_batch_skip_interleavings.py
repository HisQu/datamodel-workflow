"""A batch that skips its child's waiting review (`skip`, "review at the end"; FR-WF-4,
F-3) while the child's log moves on. The batch syncs its item from the child's log; the
skip it decides runs in the background, conditional on the entry it read, and wakes the
child's runner, which records the Workflow's end (F162). Each test holds the skip and
lets one interleaving happen in a fixed order. Fictional register entries only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.threads.batches import BatchState, HumanStepHandling
from dmw.threads.batches.persistence.items import BatchItemRepository
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from tests.threads.batch_support import (
    annotate_and_finish,
    content_annotation_workflow,
    held_skips,
    planned_batch,
    settle,
    started_turns,
    with_entries,
)
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ThreadId
    from dmw.threads.batches import BatchRecord
    from dmw.threads.batches.persistence.items import BatchItemRecord
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.connector_socket import FakeConnectorSocket
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _review_waits(world: World, socket: FakeConnectorSocket) -> BatchRecord:
    """A one-item `skip` batch whose child finished its agent step: the review waits, and
    the hub's own advance of the child has returned."""
    corpus = await with_entries(world, 1)
    reviewed = await content_annotation_workflow(world, review=True)
    batch = await planned_batch(
        world,
        corpus,
        scope={"documents": ["2/1"]},
        workflow_version=reviewed,
        human_steps=HumanStepHandling.SKIP,
    )
    await world.threads.batches.controls.start(batch.batch_id, world.host)
    await socket.wait_for("turn.start")
    (start,) = started_turns(socket)
    await annotate_and_finish(world, socket, start)
    await socket.until_handled()
    return batch


async def _child(world: World, batch: BatchRecord) -> ThreadId:
    (item,) = await world.threads.batches.storage.items.all_of(batch.batch_id)
    assert item.thread_id is not None
    return item.thread_id


async def _rename(world: World, thread_id: ThreadId) -> ThreadEntry:
    """The host writes to the child: a new title, which changes no step."""
    last = (await world.threads.runner.load(thread_id)).view.last_number
    return await world.threads.hosting.rename(
        thread_id, title="Fictional entry, renamed", expected_last_entry=last, actor=world.host
    )


async def _review_skips(world: World, thread_id: ThreadId) -> list[int]:
    """The numbers of the child's entries that skip its review."""
    return [
        entry.number
        for entry in (await world.threads.runner.load(thread_id)).path
        if isinstance(entry.payload, WorkflowEventPayload)
        and entry.payload.event is WorkflowEventKind.SKIPPED
        and entry.payload.step_key == "review"
    ]


async def _quiet(world: World) -> None:
    """Nothing left in the background: neither batch work nor a woken advance, each of
    which can start the other."""
    threads = world.threads
    async with asyncio.timeout(10):
        while not (threads.batches.background.idle and threads.wakes.idle):
            await threads.batches.background.wait()
            await threads.wakes.settled()


async def _state(world: World, batch: BatchRecord) -> BatchState:
    return (await world.threads.batches.reads.batch(batch.batch_id)).state


async def test_a_skip_written_after_the_childs_own_advance_finishes_the_batch_once_settled(
    world: World,
) -> None:
    """The skip lands only after the hub's advance of the child has returned, so the
    Workflow's end is recorded by the advance the skip wakes. A settled world has run it:
    the batch is done when `settle` returns."""
    held = held_skips(world)
    async with connected(world) as socket:
        batch = await _review_waits(world, socket)
        await asyncio.wait_for(held.reached.wait(), 5)
        held.release.set()
        await settle(world, socket)
        assert await _state(world, batch) is BatchState.COMPLETED
    assert held.skipped == ["review"]


async def test_a_skip_that_meets_a_newer_entry_is_decided_again_on_it(world: World) -> None:
    """The host renames the child between the batch's read of its log and the skip's
    write. The skip, conditional on the entry it read, is refused; the rename's own sync
    decides the skip again, on the rename."""
    held = held_skips(world)
    async with connected(world) as socket:
        batch = await _review_waits(world, socket)
        await asyncio.wait_for(held.reached.wait(), 5)
        thread_id = await _child(world, batch)
        renamed = await _rename(world, thread_id)
        held.release.set()
        await _quiet(world)

    (skip,) = await _review_skips(world, thread_id)
    assert skip > renamed.number, "the skip that was written read the rename"
    assert held.skipped == ["review"]
    assert await _state(world, batch) is BatchState.COMPLETED


async def test_an_entry_written_while_its_item_syncs_is_synced_after_it(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A round syncs the item: it reads the child's log and decides the skip. Before the
    round writes the item, the host renames the child. The rename's own sync meets the
    round's, and the round's skip was decided on the entry before the rename, so it is
    refused: only a sync of the rename can skip the review. It runs after the round's."""
    held = held_skips(world)
    async with connected(world) as socket:
        batch = await _review_waits(world, socket)
        await asyncio.wait_for(held.reached.wait(), 5)
        thread_id = await _child(world, batch)
        (item,) = await world.threads.batches.storage.items.all_of(batch.batch_id)
        syncing = asyncio.Event()
        written = asyncio.Event()
        update = BatchItemRepository.update

        async def held_write(
            repository: BatchItemRepository,
            record: BatchItemRecord,
            changes: dict[str, object],
            *,
            now: datetime,
        ) -> BatchItemRecord | None:
            if record.key == item.key and not syncing.is_set():
                syncing.set()  # the round's sync has read the log and decided the skip
                await written.wait()
            return await update(repository, record, changes, now=now)

        monkeypatch.setattr(BatchItemRepository, "update", held_write)
        round_ = asyncio.create_task(world.threads.batches.scheduler.advance(batch.batch_id))
        await asyncio.wait_for(syncing.wait(), 5)
        renamed = await _rename(world, thread_id)
        written.set()
        await asyncio.wait_for(round_, 5)
        monkeypatch.undo()
        held.release.set()
        await _quiet(world)

    assert held.skipped == ["review"], "the review is skipped once"
    (skip,) = await _review_skips(world, thread_id)
    assert skip > renamed.number
    assert await _state(world, batch) is BatchState.COMPLETED
