"""Spec: the test connector (`threads_setup.connected_connector`) keeps its connection while
the test works elsewhere for longer than the hub's silence limit, as a PC's connector does
with its heartbeat, and still loses it at that limit while the test waits on it for a frame that
never comes (`tests/api/connector_frames.py`). The hub here allows the shortest silence its
settings admit, 2 intervals of 5 s, so neither test waits the deployed 45 s. It imports only
what origin/v2's `threads_setup` has too, so its red proof runs on that code."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from dmw.api.application import create_app
from tests.api.threads_setup import (
    SERVER_ORIGIN,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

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
    with connected_connector(short_silence_world) as connector:
        time.sleep(SILENCE_SECONDS + INTERVAL_SECONDS / 2)  # the test works elsewhere, as over HTTP
        connector.send_text(message("heartbeat", {"running_turn_ids": [], "free_turn_slots": 0}))
        assert receive_until(connector, "heartbeat.ack")["type"] == "heartbeat.ack"


def test_a_test_connector_waiting_for_a_frame_that_never_comes_is_closed_at_the_hubs_limit(
    short_silence_world: ApiWorld,
) -> None:
    with connected_connector(short_silence_world) as connector:
        started = time.monotonic()
        with pytest.raises(WebSocketDisconnect) as closed:
            receive_until(connector, "turn.start")
        waited = time.monotonic() - started
    assert closed.value.code == GOING_AWAY
    assert waited >= SILENCE_SECONDS - INTERVAL_SECONDS, "closed at the hub's limit, not before"
