"""A deleted project's batch starts nothing until an administrator restores the project (F121).
Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads.batches import BatchItemKey
from dmw.threads.batches.domain.states import BatchItemEvent
from tests.threads.batch_support import planned_batch, with_entries
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_deleted_projects_batch_waits_for_a_restore(world: World) -> None:
    async with connected(world):
        pass  # The connector reports once, then goes away.
    batch = await planned_batch(world, await with_entries(world, 1), concurrency=1)
    batches = world.threads.batches
    await batches.controls.start(batch.batch_id, world.host)
    # An item due to start its Thread at the next round.
    pending = await batches.storage.items.find(BatchItemKey(batch_id=batch.batch_id, index=0))
    assert pending is not None
    running = await batches.storage.items.transition(
        pending, BatchItemEvent.START, now=world.clock.now()
    )
    assert running is not None
    assert running.thread_id is None

    world.removed_projects.removed.add(world.project_id)
    await batches.scheduler.sweep()
    waiting = await batches.storage.items.find(running.key)
    assert waiting is not None
    assert waiting.thread_id is None

    world.removed_projects.removed.clear()
    await batches.scheduler.sweep()
    started = await batches.storage.items.find(running.key)
    assert started is not None
    assert started.thread_id is not None
