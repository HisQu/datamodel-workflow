"""Spec: threads.md T-8 (#369). Every Run of a connector that left is told, however many it
hosts: the clean-up's deadline ends a database that stops answering, not work that gets on. The
event loop's clock is moved by hand and the storage is a double, so no time passes and no
database is needed; the hub, its handlers, presence and the event bus are the real ones."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.events import EventBus
from dmw.kernel.ids import ConnectorId, ThreadId, UserId
from dmw.threads.connector_hub.handlers import HandlerParts, MessageHandlers
from dmw.threads.connector_hub.hub import LEAVING_STALL_SECONDS, ConnectorHub, HubPolicy
from dmw.threads.connector_hub.transport import SocketClosed
from dmw.threads.events import ThreadStateChanged
from dmw.threads.services.turns.presence import ConnectorPresence
from tests.threads.support import (
    VALID_SIGNATURE,
    FakeClock,
    FakeConnectorSocket,
    FakeIdentity,
    FakeTokens,
)

if TYPE_CHECKING:
    from dmw.threads.connector_hub.dispatch import TurnSender
    from dmw.threads.persistence.storage import ThreadsStorage

POLICY = HubPolicy(
    mcp_endpoint_url="https://dmw.example.invalid/mcp",
    heartbeat_interval_seconds=1000,
    missed_heartbeats_before_offline=3,
    authentication_timeout_seconds=1000,
    maximum_frame_bytes=1_000_000,
    supported_protocol_versions=(1,),
    dispatch_timeout=timedelta(seconds=30),
    host_offline_grace=timedelta(seconds=60),
    turn_orphan_timeout=timedelta(seconds=600),
    reattach_on_reconnect=True,
    busy_retry_after=timedelta(seconds=5),
)


@pytest.mark.asyncio
async def test_every_run_is_told_however_long_all_of_them_take(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each answer takes most of the deadline, so two of them outlast it."""
    runs = [ThreadId.generate() for _ in range(4)]
    loop = asyncio.get_running_loop()
    clock, passed = loop.time, 0.0
    monkeypatch.setattr(loop, "time", lambda: clock() + passed)

    async def hosted(*_: object) -> list[SimpleNamespace]:
        return [SimpleNamespace(thread_id=run) for run in runs]

    async def answered_late(_thread_id: ThreadId) -> None:
        nonlocal passed
        passed += 0.6 * LEAVING_STALL_SECONDS
        for _ in range(3):  # the loop's turns in which a deadline that has passed ends the work
            await asyncio.sleep(0)

    async def stored(*_: object) -> None:
        return None

    threads = SimpleNamespace(list_attached_to=hosted, note_runtime_changed=answered_late)
    reports = SimpleNamespace(mark_seen=stored)
    storage = cast("ThreadsStorage", SimpleNamespace(threads=threads, reports=reports))
    connector_id, now, events = ConnectorId.generate(), FakeClock().now, EventBus()
    identity = FakeIdentity(connectors={connector_id: UserId.generate()})
    presence = ConnectorPresence(now())
    hub = ConnectorHub(
        policy=POLICY,
        identity=identity,
        tokens=FakeTokens(),
        storage=storage,
        presence=presence,
        now=now,
    )
    parts = SimpleNamespace(storage=storage, events=events, hub=hub, now=now)
    handlers = MessageHandlers(cast("HandlerParts", parts))
    hub.connect(handlers, cast("TurnSender", SimpleNamespace()))
    told: list[ThreadId] = []

    async def note(event: ThreadStateChanged) -> None:
        told.append(event.thread_id)

    events.subscribe(ThreadStateChanged, note)
    socket = FakeConnectorSocket()
    serving = asyncio.create_task(hub.serve(socket))
    await socket.wait_for("auth.challenge")
    socket.push(
        "auth.response",
        {
            "connector_id": str(connector_id),
            "signature": VALID_SIGNATURE,
            "connector_version": "0.0.1-fictional",
            "protocol_versions": [1],
            "features": [],
        },
    )
    await socket.wait_for("connection.welcome")
    assert presence.is_online(connector_id)
    socket.inbound.put_nowait(SocketClosed())
    await serving
    assert not presence.is_online(connector_id)
    assert told == runs
