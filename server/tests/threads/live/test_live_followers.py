"""What the live hub keeps and reads for the browsers following a Thread (threads.md T-15):
progress of a running turn is kept for late subscribers and dropped when the turn ends,
whether or not anyone followed it, and each Thread event is folded once for all followers."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pydantic import TypeAdapter

from dmw.kernel.events import EventBus
from dmw.threads.domain.entries import MessagePayload, user_author
from dmw.threads.events import ThreadEntryAppended
from dmw.threads.live.hub import LiveHub, LivePolicy
from dmw.threads.live.messages import ServerToBrowserMessage, TurnSnapshotMessage
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog
from dmw.threads.services.thread_reads.reads import ThreadReads
from tests.support import at
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.services.thread_reads.reads import ThreadOverview
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


class Browser:
    def __init__(self) -> None:
        self.messages: list[ServerToBrowserMessage] = []

    async def send(self, text: str) -> None:
        self.messages.append(TypeAdapter(ServerToBrowserMessage).validate_json(text))

    def of_type(self, message_type: str) -> list[ServerToBrowserMessage]:
        return [message for message in self.messages if message.type == message_type]

    def snapshot_turns(self) -> list[str]:
        return [
            message.turn_id for message in self.messages if isinstance(message, TurnSnapshotMessage)
        ]


async def _last_number(world: World, thread_id: ThreadId) -> int:
    return (await world.threads.reads.overview(thread_id)).loaded.view.last_number


async def test_a_finished_turns_progress_is_gone_for_a_browser_that_returns_later(
    world: World,
) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate the fictional entry",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    hub = world.threads.live
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        socket.push(
            "turn.progress",
            {
                "turn_id": turn_id,
                "progress_sequence": 1,
                "events": [{"kind": "message_delta", "message_index": 0, "text": "Fictional"}],
            },
        )
        await socket.until_handled()

        during = Browser()
        connection = hub.open(during, world.host)
        await hub.subscribe(connection, thread_id, await _last_number(world, thread_id))
        hub.close(connection)
        assert during.snapshot_turns() == [turn_id]

        socket.push("turn.finished", finished_payload(turn_id))
        await socket.wait_for("turn.finished.ack")

    after = Browser()
    connection = hub.open(after, world.host)
    await hub.subscribe(connection, thread_id, await _last_number(world, thread_id))
    assert after.snapshot_turns() == []
    assert len(after.of_type("thread_state")) == 1


async def test_one_thread_event_is_folded_once_for_all_its_followers(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Fictional discussion",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    hub = LiveHub(
        world.threads.reads,
        LivePolicy(maximum_backfill_entries=1000, maximum_subscriptions_per_connection=5),
    )
    browsers = [Browser() for _ in range(3)]
    for browser in browsers:
        await hub.subscribe(hub.open(browser, world.host), thread_id, 1)
        browser.messages.clear()

    overview = ThreadReads.overview
    folds: list[ThreadId] = []

    async def counted(reads: ThreadReads, counted_id: ThreadId) -> ThreadOverview:
        folds.append(counted_id)
        return await overview(reads, counted_id)

    monkeypatch.setattr(ThreadReads, "overview", counted)
    log = ThreadLog(world.threads.storage, events=EventBus(), now=world.clock.now, retry_limit=10)
    appended = await log.append(
        loaded.thread,
        EntryDraft(
            author=user_author(world.host),
            payload=MessagePayload(
                kind="message", text="Fictional note", mentions=(), addresses_agent=False
            ),
        ),
        expected_last=None,
    )
    await hub.on_entry_appended(
        ThreadEntryAppended(
            thread_id=thread_id, project_id=world.project_id, number=appended.entry.number
        )
    )

    assert folds == [thread_id]
    for browser in browsers:
        assert [message.type for message in browser.messages] == ["entries", "thread_state"]
        assert browser.messages[1] == browsers[0].messages[1]
