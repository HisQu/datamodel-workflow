"""Connecting a fake connector to the hub of a test world."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast

from dmw.kernel.ids import ConnectorId
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import CloseCode
from dmw.threads.connector_hub.transport import TextFrame
from dmw.threads.protocol.draft_messages import RUN_BOXES_FEATURE
from dmw.threads.server_keys.device_keys import DeviceKey
from dmw.threads.server_keys.server_host import InProcessSocket, ServerHost
from tests.threads.fictional_threads import capability_report
from tests.threads.support import VALID_SIGNATURE, FakeConnectorSocket

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pydantic import JsonValue

    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.server_keys.turns import ServerTurnRunner
    from tests.threads.support import World


async def server_host_features() -> list[str]:
    """The features the server's own host (server keys) announces in its handshake: the real
    host answers a challenge on its socket, whose hub end the test holds."""
    async with server_host(cast("ServerTurnRunner", object())) as (_, socket):
        await socket.send(
            compact_json_text({"type": "auth.challenge", "payload": {"nonce": "fictional-nonce"}})
        )
        response = await next_from_host(socket)
    assert response["type"] == "auth.response"
    payload = response["payload"]
    assert isinstance(payload, dict)
    features = payload["features"]
    assert isinstance(features, list)
    return [str(feature) for feature in features]


@asynccontextmanager
async def server_host(
    runner: ServerTurnRunner,
) -> AsyncIterator[tuple[ServerHost, InProcessSocket]]:
    """A started server host whose turns `runner` runs, and the socket through which the test
    speaks as its hub."""
    hub = _HubEnd()
    host = ServerHost(
        connector_id=ConnectorId.generate(),
        device_key=DeviceKey.generate(),
        hub=cast("ConnectorHub", hub),
        runner=runner,
        report=_no_report,
        authentication_message=lambda _connector, nonce: nonce.encode(),
        version="0.0.1-fictional",
        now=lambda: datetime.now(UTC),
    )
    host.start()
    try:
        await asyncio.wait_for(hub.served.wait(), 5)
        assert hub.socket is not None
        yield host, hub.socket
    finally:
        await host.stop()


async def next_from_host(
    socket: InProcessSocket, *, within_seconds: float = 5
) -> dict[str, JsonValue]:
    """The next message the server host sends its hub."""
    frame = await asyncio.wait_for(socket.receive(), within_seconds)
    assert isinstance(frame, TextFrame)
    message = json.loads(frame.text)
    assert isinstance(message, dict)
    return cast("dict[str, JsonValue]", message)


class _HubEnd:
    """The hub's end of the server host's socket, kept for the test to speak through."""

    def __init__(self) -> None:
        self.socket: InProcessSocket | None = None
        self.served = asyncio.Event()

    async def serve(self, socket: InProcessSocket) -> None:
        self.socket = socket
        self.served.set()


def _no_report() -> CapabilityReport:
    message = "The handshake reads no capability report."
    raise AssertionError(message)


@asynccontextmanager
async def connected(
    world: World,
    *,
    connector_id: ConnectorId | None = None,
    hello: bool = True,
    running_turns: list[dict[str, str]] | None = None,
    pending_results: list[str] | None = None,
    live_sessions: list[str] | None = None,
    features: list[str] | None = None,
    report: dict[str, JsonValue] | None = None,
) -> AsyncIterator[FakeConnectorSocket]:
    """A fake connector, authenticated (and with its hello sent), until the block ends."""
    socket = FakeConnectorSocket()
    serving = asyncio.create_task(world.threads.connector_hub.serve(socket))
    await socket.wait_for("auth.challenge")
    socket.push(
        "auth.response",
        {
            "connector_id": str(connector_id or world.connector_id),
            "signature": VALID_SIGNATURE,
            "connector_version": "0.0.1-fictional",
            "protocol_versions": [1],
            # Unnamed: a current connector's, which keeps a Run's box (threads.md T-3b, T-3c).
            "features": features if features is not None else [RUN_BOXES_FEATURE],
        },
    )
    await socket.wait_for("connection.welcome")
    if hello:
        socket.push(
            "connector.hello",
            {
                "report": report or capability_report(),
                "running_turns": running_turns or [],
                "live_agent_sessions": live_sessions or [],
                "pending_result_turn_ids": pending_results or [],
            },
        )
        await socket.wait_for("connector.hello.ack")
    try:
        yield socket
    finally:
        await socket.close(CloseCode.NORMAL)
        await asyncio.wait_for(serving, 5)
