"""Spec: threads.md T-8 and FR-THREAD-4 (#369). A connector whose connection has ended is
offline, however the connection ended, a cancel included: when it was last heard from is
stored, the followers of the Runs it hosts are told, and each Run stays live for the host's
grace and is saved after it. Fictional data only. It imports only what origin/v2's test support
has too, so its red proof runs on that code."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.threads import CloseCode, ThreadState
from dmw.threads.connector_hub.handlers import MessageHandlers
from dmw.threads.connector_hub.transport import SocketClosed
from dmw.threads.events import ThreadStateChanged
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from dmw.kernel.ids import ThreadId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

HELD_WITHIN_SECONDS = 10.0
PAST_THE_GRACE = timedelta(seconds=61)
"""The test world's `host_offline_grace_seconds` is 60 (`threads_settings_toml`)."""


async def _run(world: World) -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Ask about the fictional entry",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="cleanup-start",
    )
    return loaded.thread.thread_id


def _changes(world: World) -> list[ThreadId]:
    """The Runs whose followers are told of a change, from now on."""
    changed: list[ThreadId] = []

    async def note(event: ThreadStateChanged) -> None:
        changed.append(event.thread_id)

    world.events.subscribe(ThreadStateChanged, note)
    return changed


async def _state(world: World, thread_id: ThreadId) -> ThreadState:
    return (await world.threads.reads.overview(thread_id)).loaded.view.state


async def _assert_left(
    world: World, thread_id: ThreadId, changed: list[ThreadId], *, heard_after: datetime
) -> None:
    assert not world.threads.presence.is_online(world.connector_id)
    assert world.threads.connector_hub.connections() == []
    assert changed == [thread_id], "the Run it hosted was told once"
    report = await world.threads.storage.reports.find(world.connector_id)
    assert report is not None
    assert report.last_seen_at > heard_after

    await world.threads.maintenance.sweep()
    assert await _state(world, thread_id) is ThreadState.LIVE, "within the grace"
    world.clock.advance(PAST_THE_GRACE)
    await world.threads.maintenance.sweep()
    assert await _state(world, thread_id) is ThreadState.SAVED, "after the grace"


async def test_a_connection_cancelled_while_a_listener_works_for_it_is_cleaned_up(
    world: World,
) -> None:
    thread_id = await _run(world)
    async with connected(world):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    changed = _changes(world)
    held: asyncio.Queue[asyncio.Task[None] | None] = asyncio.Queue()

    async def hold(_connection: ConnectorConnection) -> None:
        held.put_nowait(asyncio.current_task())
        await asyncio.Event().wait()

    world.threads.connector_hub.on_connected(hold)
    world.clock.advance(timedelta(seconds=30))
    returned_after = world.clock.current
    with pytest.raises(asyncio.CancelledError):  # noqa: PT012 - the served task ends the block
        async with connected(world, hello=False):
            serving = await asyncio.wait_for(held.get(), HELD_WITHIN_SECONDS)
            assert serving is not None
            assert world.threads.presence.is_online(world.connector_id)
            serving.cancel()
    await _assert_left(world, thread_id, changed, heard_after=returned_after)


@pytest.mark.parametrize("held_at", ["socket close", "last seen", "telling its Runs"])
async def test_a_cancel_inside_the_clean_up_does_not_cut_it_short(
    world: World, monkeypatch: pytest.MonkeyPatch, held_at: str
) -> None:
    thread_id = await _run(world)
    served: list[asyncio.Task[None] | None] = []
    reached, released = asyncio.Event(), asyncio.Event()

    async def note_task(_connection: ConnectorConnection) -> None:
        served.append(asyncio.current_task())

    def holding[**Args](step: Callable[Args, Awaitable[None]]) -> Callable[Args, Awaitable[None]]:
        async def held(*args: Args.args, **kwargs: Args.kwargs) -> None:
            reached.set()
            await released.wait()
            await step(*args, **kwargs)

        return held

    world.threads.connector_hub.on_connected(note_task)
    with pytest.raises(asyncio.CancelledError):  # noqa: PT012 - the served task ends the block
        async with connected(world) as socket:
            await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
            world.clock.advance(timedelta(seconds=30))
            beat_after = world.clock.current
            socket.push("heartbeat", {"running_turn_ids": [], "free_turn_slots": None})
            await socket.until_handled()
            changed = _changes(world)
            match held_at:
                case "socket close":
                    monkeypatch.setattr(socket, "close", holding(socket.close))
                case "last seen":
                    reports = type(world.threads.storage.reports)
                    monkeypatch.setattr(reports, "mark_seen", holding(reports.mark_seen))
                case _:
                    left = holding(MessageHandlers.connector_left)
                    monkeypatch.setattr(MessageHandlers, "connector_left", left)
            socket.inbound.put_nowait(SocketClosed())
            await asyncio.wait_for(reached.wait(), HELD_WITHIN_SECONDS)
            (serving,) = served
            assert serving is not None
            serving.cancel()
            released.set()
    await _assert_left(world, thread_id, changed, heard_after=beat_after)


async def test_a_connection_cancelled_while_it_replaces_another_leaves_neither(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with connected(world) as first:

        async def cancelled(_text: str) -> None:
            serving = asyncio.current_task()
            assert serving is not None
            serving.cancel()
            await asyncio.Event().wait()

        monkeypatch.setattr(first, "send", cancelled)
        with pytest.raises(AssertionError, match="Socket closed before"):
            async with connected(world):
                pass
        assert first.closed_with is CloseCode.REPLACED
    assert not world.threads.presence.is_online(world.connector_id)
