"""Spec: the test connector (`threads_setup.connected_connector`) keeps its connection while
the test works elsewhere for longer than the hub's silence limit, as a PC's connector does
with its heartbeat, and still loses it at that limit while the test waits on it for a frame that
never comes (`tests/api/connector_frames.py`); once it leaves, the server counts it offline,
whatever the server was doing for it. The hub here allows the shortest silence its
settings admit, 2 intervals of 5 s, so no test waits the deployed 45 s. It imports only
what origin/v2's `threads_setup` has too, so its red proof runs on that code."""

from __future__ import annotations

import asyncio
import json
import threading
import time
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from dmw.api.application import create_app
from dmw.threads.connector_hub.handlers import MessageHandlers
from tests.api.threads_setup import (
    SERVER_ORIGIN,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from starlette.testclient import WebSocketTestSession

    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.protocol.connector_messages import ConnectorToServerMessage
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

INTERVAL_SECONDS: Final = 5
MISSED_BEFORE_OFFLINE: Final = 2
SILENCE_SECONDS: Final = INTERVAL_SECONDS * MISSED_BEFORE_OFFLINE
GOING_AWAY: Final = 1001
"""The close code the hub ends a silent connector with (`CloseCode.GOING_AWAY`)."""


@pytest.fixture
def short_silence_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            "[threads]\n[threads.connector_hub]\n"
            f'public_origin = "{SERVER_ORIGIN}"\n'
            f"heartbeat_interval_seconds = {INTERVAL_SECONDS}\n"
            f"missed_heartbeats_before_offline = {MISSED_BEFORE_OFFLINE}\n"
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def test_a_test_connector_kept_busy_past_the_hubs_silence_limit_is_still_connected(
    short_silence_world: ApiWorld,
) -> None:
    """Past two silence limits, so one heartbeat alone would not keep it; the answer awaited is
    the one to the test's own heartbeat, not an earlier one queued."""
    with connected_connector(short_silence_world) as connector:
        time.sleep(2 * SILENCE_SECONDS + INTERVAL_SECONDS / 2)  # the test works elsewhere
        sent = message("heartbeat", {"running_turn_ids": [], "free_turn_slots": 0})
        connector.send_text(sent)
        own = json.loads(sent)["message_id"]
        while receive_until(connector, "heartbeat.ack")["in_reply_to"] != own:
            pass


def test_a_test_connector_waiting_for_a_frame_that_never_comes_is_closed_at_the_hubs_limit(
    short_silence_world: ApiWorld,
) -> None:
    """The wait has a deadline of its own, so a connector kept alive fails here, never hangs."""
    ended: list[WebSocketDisconnect] = []

    def wait_for_a_turn(connector: WebSocketTestSession) -> None:
        try:
            receive_until(connector, "turn.start")
        except WebSocketDisconnect as closed:
            ended.append(closed)

    with connected_connector(short_silence_world) as connector:
        started = time.monotonic()
        waiter = threading.Thread(target=wait_for_a_turn, args=(connector,), daemon=True)
        waiter.start()
        waiter.join(3 * SILENCE_SECONDS)
        waited = time.monotonic() - started
        assert ended, f"still connected after {waited:.0f} s of waiting on the socket"
    assert ended[0].code == GOING_AWAY
    assert waited >= SILENCE_SECONDS - INTERVAL_SECONDS, "closed at the hub's limit, not before"


def test_a_test_connector_that_leaves_while_the_server_handles_its_frame_is_offline(
    short_silence_world: ApiWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The server is still at work on a frame when the connector leaves, as on a loaded host. The
    slow handling is a double; the rest is the real path."""
    world = short_silence_world
    handle = MessageHandlers.handle
    handling = threading.Event()

    async def slowly(
        handlers: MessageHandlers, connection: ConnectorConnection, frame: ConnectorToServerMessage
    ) -> None:
        handling.set()
        for _ in range(10):
            await asyncio.sleep(0.05)
        await handle(handlers, connection, frame)

    with connected_connector(world) as connector:
        monkeypatch.setattr(MessageHandlers, "handle", slowly)
        connector.send_text(message("heartbeat", {"running_turn_ids": [], "free_turn_slots": 0}))
        assert handling.wait(SILENCE_SECONDS)
    (listed,) = each(world.client.get("/api/connectors", headers=world.headers).json())
    assert at(listed, "status", "online") is False
