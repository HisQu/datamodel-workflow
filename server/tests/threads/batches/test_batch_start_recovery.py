"""Spec: a batch item's child Thread whose start was cut off between its record and its first
entry is completed by its start owner, as it was meant, and the item runs on; it neither
fails nor links a Thread that cannot load (BA15D-01's sibling). Fictional register entries
only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads.batches import BatchItemKey, BatchItemState, BatchState
from dmw.threads.batches.domain.states import BatchItemEvent
from dmw.threads.domain.entries import ThreadStartedPayload
from dmw.threads.services.thread_log.log import ThreadLog
from tests.threads.batch_support import planned_batch, with_entries
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_log.log import AppendedEntry, EntryDraft
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


class _Stop(Exception):  # noqa: N818 - the server's stop, not an error it handles
    """The server stops here."""


async def test_a_child_start_cut_off_before_its_first_entry_is_completed(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with connected(world):
        pass  # The connector reports once, then goes away.
    batch = await planned_batch(world, await with_entries(world, 1), concurrency=1)
    batches = world.threads.batches
    await batches.controls.start(batch.batch_id, world.host)
    assert (await batches.reads.batch(batch.batch_id)).state is BatchState.PAUSED
    pending = await batches.storage.items.find(BatchItemKey(batch_id=batch.batch_id, index=0))
    assert pending is not None
    running = await batches.storage.items.transition(
        pending, BatchItemEvent.START, now=world.clock.now()
    )
    assert running is not None
    append = ThreadLog.append

    async def stopping_append(
        self: ThreadLog, thread: ThreadRecord, draft: EntryDraft, *, expected_last: int | None
    ) -> AppendedEntry:
        if isinstance(draft.payload, ThreadStartedPayload):
            raise _Stop
        return await append(self, thread, draft, expected_last=expected_last)

    # The server stops right after the child Thread's record is written.
    monkeypatch.setattr(ThreadLog, "append", stopping_append)
    current = await batches.reads.batch(batch.batch_id)
    with pytest.raises(_Stop):
        await batches.scheduler._items.ensure_running(current, running)  # noqa: SLF001
    monkeypatch.setattr(ThreadLog, "append", append)
    key = running.attempt_key.thread_creation_key
    made = await world.threads.storage.threads.find_by_creation_key(world.host, key)
    assert made is not None
    assert await world.threads.storage.entries.find(made.thread_id, 1) is None

    await batches.scheduler.sweep()
    await batches.scheduler.sweep()

    linked = await batches.storage.items.find(running.key)
    assert linked is not None
    assert linked.state is BatchItemState.RUNNING, linked.problem
    assert linked.thread_id == made.thread_id, "the Thread its start made, completed"
    loaded = await world.threads.runner.load(made.thread_id)
    assert isinstance(loaded.path[0].payload, ThreadStartedPayload)
