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
from dmw.threads.connector_hub import connection, hub
from dmw.threads.connector_hub.handlers import MessageHandlers
from dmw.threads.connector_hub.transport import SocketClosed
from dmw.threads.events import ThreadStateChanged
from tests.threads.hub_support import connected
from tests.threads.support import VALID_SIGNATURE, FakeConnectorSocket
from tests.threads.waiting import CONDITION_TIMEOUT_SECONDS

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime

    from dmw.kernel.ids import ThreadId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.persistence.threads import ThreadRepository
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

HELD_WITHIN_SECONDS = 10.0
PAST_THE_GRACE = timedelta(seconds=61)
"""The test world's `host_offline_grace_seconds` is 60 (`threads_settings_toml`)."""


async def _run(world: World, client_key: str = "cleanup-start") -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Ask about the fictional entry",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key=client_key,
    )
    return loaded.thread.thread_id


async def _connecting(
    world: World, *, answer: bool = True
) -> tuple[FakeConnectorSocket, asyncio.Task[None]]:
    """A connector that has its challenge (and answered it), and the hub's task serving it."""
    socket = FakeConnectorSocket()
    serving = asyncio.create_task(world.threads.connector_hub.serve(socket))
    await socket.wait_for("auth.challenge")
    if answer:
        _answer_challenge(world, socket)
    return socket, serving


def _answer_challenge(world: World, socket: FakeConnectorSocket) -> None:
    socket.push(
        "auth.response",
        {
            "connector_id": str(world.connector_id),
            "signature": VALID_SIGNATURE,
            "connector_version": "0.0.1-fictional",
            "protocol_versions": [1],
            "features": [],
        },
    )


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


async def test_a_store_that_never_answers_holds_neither_the_clean_up_nor_the_word_to_its_runs(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cancelled twice, as by a server that stops, while the database never answers."""
    monkeypatch.setattr(hub, "LEAVING_STALL_SECONDS", 0.2, raising=False)
    thread_id = await _run(world)
    async with connected(world):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    changed = _changes(world)
    reached, released = asyncio.Event(), asyncio.Event()

    async def stalled(*_: object) -> None:
        reached.set()
        await released.wait()

    monkeypatch.setattr(type(world.threads.storage.reports), "mark_seen", stalled)
    socket, serving = await _connecting(world)
    await socket.wait_for("connection.welcome")
    socket.inbound.put_nowait(SocketClosed())
    await asyncio.wait_for(reached.wait(), HELD_WITHIN_SECONDS)
    for _ in range(2):
        serving.cancel()
        await asyncio.sleep(0)
    ended, _ = await asyncio.wait({serving}, timeout=HELD_WITHIN_SECONDS)
    released.set()
    assert ended, "the clean-up has a deadline of its own"
    assert not world.threads.presence.is_online(world.connector_id)
    assert changed == [thread_id]


async def test_every_run_is_told_however_long_all_of_them_take(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The database answers each time, and all the answers together outlast the deadline."""
    monkeypatch.setattr(hub, "LEAVING_STALL_SECONDS", 5.0)
    runs = [await _run(world, f"cleanup-start-{number}") for number in range(3)]
    threads = type(world.threads.storage.threads)
    note = threads.note_runtime_changed

    served: list[asyncio.Task[None] | None] = []

    async def slowly(stored: ThreadRepository, thread_id: ThreadId) -> None:
        await asyncio.sleep(2)
        await note(stored, thread_id)

    async def note_task(_connection: ConnectorConnection) -> None:
        served.append(asyncio.current_task())

    world.threads.connector_hub.on_connected(note_task)
    async with connected(world) as socket:
        for thread_id in runs:
            await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        changed = _changes(world)
        monkeypatch.setattr(threads, "note_runtime_changed", slowly)
        socket.inbound.put_nowait(SocketClosed())
        (serving,) = served
        assert serving is not None
        await asyncio.wait({serving}, timeout=CONDITION_TIMEOUT_SECONDS)
    assert len(changed) == len(runs)
    assert set(changed) == set(runs)


async def test_a_connection_whose_welcome_cannot_be_sent_is_offline_at_once(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its connection has ended already, so no listener works for it first."""
    released = asyncio.Event()

    async def hold(_connection: ConnectorConnection) -> None:
        await released.wait()

    async def broken(_connection: ConnectorConnection, _text: str) -> bool:
        return False

    world.threads.connector_hub.on_connected(hold)
    socket, serving = await _connecting(world, answer=False)
    monkeypatch.setattr(connection.ConnectorConnection, "send", broken)
    _answer_challenge(world, socket)
    ended, _ = await asyncio.wait({serving}, timeout=HELD_WITHIN_SECONDS)
    online = world.threads.presence.is_online(world.connector_id)
    released.set()
    socket.inbound.put_nowait(SocketClosed())
    await asyncio.wait({serving}, timeout=HELD_WITHIN_SECONDS)
    assert not online
    assert ended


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
        second, serving = await _connecting(world)
        await asyncio.wait({serving}, timeout=HELD_WITHIN_SECONDS)
        assert serving.cancelled()
        assert first.closed_with is CloseCode.REPLACED
        assert second.closed_with is CloseCode.NORMAL
        assert not world.threads.presence.is_online(world.connector_id)
