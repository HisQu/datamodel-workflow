"""An idempotent retry repairs effects after a durable Thread entry insert."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest

from dmw.kernel.events import EventBus
from dmw.threads.events import ThreadEntryAppended
from dmw.threads.persistence.threads import ThreadRepository
from dmw.threads.services.thread_log.log import ThreadLog
from tests.threads.services.thread_log.test_thread_log import _free_thread, _message

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize("boundary", ["metadata", "event"])
async def test_retry_completes_post_insert_effects(
    world: World, monkeypatch: pytest.MonkeyPatch, boundary: str
) -> None:
    loaded = await _free_thread(world)
    storage = world.threads.storage
    events = EventBus()
    published: list[ThreadEntryAppended] = []

    async def observe(event: ThreadEntryAppended) -> None:
        published.append(event)

    events.subscribe(ThreadEntryAppended, observe)
    log = ThreadLog(storage, events=events, now=world.clock.now, retry_limit=5)
    draft = _message(world, "Recover this fictional message.", "recover-message")
    with monkeypatch.context() as patch:
        if boundary == "metadata":
            patch.setattr(
                ThreadRepository, "note_appended", AsyncMock(side_effect=RuntimeError("fault"))
            )
        else:
            patch.setattr(EventBus, "publish", AsyncMock(side_effect=RuntimeError("fault")))
        with pytest.raises(RuntimeError, match="fault"):
            await log.append(loaded.thread, draft, expected_last=1)

    assert await log.last_number(loaded.thread) == 2
    assert published == []
    retry = await log.append(loaded.thread, draft, expected_last=1)
    assert not retry.created
    assert retry.entry.number == 2
    record = await storage.threads.find(loaded.thread.thread_id)
    assert record is not None
    assert record.last_entry_number == 2
    assert record.last_entry_at == retry.entry.at
    assert [event.number for event in published] == [2]

    newer = await log.append(
        loaded.thread, _message(world, "Later message.", "later"), expected_last=2
    )
    await log.append(loaded.thread, draft, expected_last=1)
    record = await storage.threads.find(loaded.thread.thread_id)
    assert record is not None
    assert record.last_entry_number == newer.entry.number
    assert record.last_entry_at == newer.entry.at
    assert await log.last_number(loaded.thread) == 3
