"""Live backfill must cross the public reads' 200-entry page boundary."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pydantic import TypeAdapter

from dmw.kernel.events import EventBus
from dmw.threads.domain.entries import user_author
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.events import ThreadEntryAppended
from dmw.threads.live.hub import LiveHub, LivePolicy
from dmw.threads.live.messages import ServerToBrowserMessage
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


class Browser:
    def __init__(self) -> None:
        self.messages: list[ServerToBrowserMessage] = []

    async def send(self, text: str) -> None:
        self.messages.append(TypeAdapter(ServerToBrowserMessage).validate_json(text))

    async def close(self) -> None:
        """Only a browser that fell behind is closed; this one reads everything."""


async def _history(world: World, count: int) -> LoadedThread:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Fictional long history",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    log = ThreadLog(world.threads.storage, events=EventBus(), now=world.clock.now, retry_limit=10)
    for index in range(1, count):
        await log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(world.host),
                payload=MessagePayload(
                    kind="message",
                    text=f"Fictional note {index}",
                    mentions=(),
                ),
            ),
            expected_last=None,
        )
    return loaded


@pytest.mark.parametrize("count", [201, 1000, 1001])
async def test_subscription_pages_to_head_or_requests_resync(world: World, count: int) -> None:
    loaded = await _history(world, count)
    hub = LiveHub(
        world.threads.reads,
        LivePolicy(
            maximum_backfill_entries=1000,
            maximum_subscriptions_per_connection=5,
            maximum_queued_messages_per_connection=10,
        ),
    )
    browser = Browser()
    connection = hub.open(browser, world.host)
    await hub.subscribe(connection, loaded.thread.thread_id, 0)
    numbers = [
        entry.number
        for message in browser.messages
        if message.type == "entries"
        for entry in message.entries
    ]
    if count > 1000:
        assert numbers == []
        assert browser.messages[-1].type == "resync_required"
        assert loaded.thread.thread_id not in connection.subscriptions
    else:
        assert numbers == list(range(1, count + 1))
        state = browser.messages[-1]
        assert state.type == "thread_state"
        assert state.facts.projection.through_entry == count


async def test_live_event_pages_a_gap_larger_than_one_read_page(world: World) -> None:
    loaded = await _history(world, 201)
    thread_id = loaded.thread.thread_id
    hub = LiveHub(
        world.threads.reads,
        LivePolicy(
            maximum_backfill_entries=1000,
            maximum_subscriptions_per_connection=5,
            maximum_queued_messages_per_connection=10,
        ),
    )
    browser = Browser()
    connection = hub.open(browser, world.host)
    await hub.subscribe(connection, thread_id, 201)
    connection.subscriptions[thread_id].last_sent = 0
    browser.messages.clear()
    await hub.on_entry_appended(
        ThreadEntryAppended(
            thread_id=thread_id,
            project_id=world.project_id,
            number=201,
        )
    )
    numbers = [
        entry.number
        for message in browser.messages
        if message.type == "entries"
        for entry in message.entries
    ]
    assert numbers == list(range(1, 202))
