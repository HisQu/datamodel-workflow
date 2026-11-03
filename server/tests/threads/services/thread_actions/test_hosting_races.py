"""The host's attach, detach and close are decided on the log as it is when they are written
(threads.md T-1, T-8). The host names no revision for them, so another writer's entry landing
between their read and their write makes them decide again on the new log: they go through,
or fail only for a reason that now holds, never with `thread_log_conflict`. Each test lets one
write in at that moment. Fictional people and devices only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import HostingChange, HostingChangedPayload
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.services.thread_log.log import ThreadLog
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_log.log import AppendedEntry, EntryDraft
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _start(world: World) -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional Thread its host saves",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="races",
    )
    return loaded.thread.thread_id


def _a_message_lands_before_the_host_change(
    world: World, monkeypatch: pytest.MonkeyPatch, thread_id: ThreadId
) -> None:
    """The host's message lands once the next host change is decided, before it is written:
    another writer's entry between the change's read and its write."""
    append = ThreadLog.append
    armed = True

    async def message_then_append(
        log: ThreadLog, thread: ThreadRecord, draft: EntryDraft, *, expected_last: int | None
    ) -> AppendedEntry:
        nonlocal armed
        if armed and isinstance(draft.payload, HostingChangedPayload):
            armed = False
            await world.threads.conversation.append_message(
                thread_id, text="A fictional note.", mentions=(), client_key="meanwhile",
                actor=world.host,
            )  # fmt: skip
            await world.threads.wakes.settled()  # and what it asked for is requested (F162)
        return await append(log, thread, draft, expected_last=expected_last)

    monkeypatch.setattr(ThreadLog, "append", message_then_append)


async def _last_hosting_change(world: World, thread_id: ThreadId) -> HostingChange:
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    kinds = [entry.kind.value for entry in entries]
    assert "message" in kinds, "the message landed"
    last = entries[-1].payload
    assert isinstance(last, HostingChangedPayload), kinds
    return last.change


async def test_a_save_goes_through_when_another_entry_lands_meanwhile(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    thread_id = await _start(world)

    async with connected(world):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        _a_message_lands_before_the_host_change(world, monkeypatch, thread_id)
        saved = await world.threads.hosting.detach(thread_id, world.host)

    assert saved.view.state is ThreadState.SAVED
    assert await _last_hosting_change(world, thread_id) is HostingChange.SAVED


async def test_an_attach_goes_through_when_another_entry_lands_meanwhile(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    thread_id = await _start(world)

    async with connected(world):
        _a_message_lands_before_the_host_change(world, monkeypatch, thread_id)
        live = await world.threads.hosting.attach(thread_id, world.connector_id, world.host)

    assert (live.view.state, live.view.attached_connector) == (
        ThreadState.LIVE,
        str(world.connector_id),
    )
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    went_live = [
        entry.number
        for entry in entries
        if isinstance(entry.payload, HostingChangedPayload)
        and entry.payload.change is HostingChange.WENT_LIVE
    ]
    message = next(entry.number for entry in entries if entry.kind.value == "message")
    assert len(went_live) == 1
    assert went_live[0] > message, "decided on the log with the message"


async def test_a_close_is_decided_again_and_a_turn_opened_meanwhile_holds_it(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The message meanwhile asks the agent for a reply; the close, decided again, finds that
    turn open and refuses as it would have, had it read the log after it."""
    thread_id = await _start(world)

    async with connected(world) as socket:
        live = await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        _a_message_lands_before_the_host_change(world, monkeypatch, thread_id)
        with pytest.raises(DmwError) as closing:
            await world.threads.hosting.close(
                thread_id, world.host, actor_administers_project=False
            )
        await socket.wait_for("turn.start")

    assert closing.value.code is ErrorCode.THREAD_BUSY
    view = (await world.threads.runner.load(thread_id)).view
    assert view.state is ThreadState.LIVE
    assert view.last_number > live.view.last_number, "the message and its turn, no close"
