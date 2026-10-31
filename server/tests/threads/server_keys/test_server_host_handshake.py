"""Spec: the server's own host (server keys, ADR-0023) is of the server's release, so its
handshake announces the feature of every input purpose the server sends only to a connector
that agreed it (connector-protocol.md, Versioning and features). Otherwise the hub refuses
such a turn before it reaches the host's `_turn_messages`, which renders it (WD-1+3 S2-D1: a
step's own agent instructions on server keys)."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.ids import ConnectorId
from dmw.kernel.json_forms import compact_json_text
from dmw.threads.connector_hub.transport import TextFrame
from dmw.threads.protocol.turns import INPUT_PURPOSE_FEATURES
from dmw.threads.server_keys.device_keys import DeviceKey
from dmw.threads.server_keys.server_host import InProcessSocket, ServerHost

if TYPE_CHECKING:
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.server_keys.turns import ServerTurnRunner

pytestmark = pytest.mark.asyncio


class _Hub:
    """The hub's end of the host's socket, kept for the test to speak through."""

    def __init__(self) -> None:
        self.socket: InProcessSocket | None = None
        self.served = asyncio.Event()

    async def serve(self, socket: InProcessSocket) -> None:
        self.socket = socket
        self.served.set()


def _no_report() -> CapabilityReport:
    message = "The handshake reads no capability report."
    raise AssertionError(message)


async def test_the_servers_host_announces_every_input_purpose_the_server_gates() -> None:
    hub = _Hub()
    host = ServerHost(
        connector_id=ConnectorId.generate(),
        device_key=DeviceKey.generate(),
        hub=cast("ConnectorHub", hub),
        runner=cast("ServerTurnRunner", object()),
        report=_no_report,
        authentication_message=lambda _connector, nonce: nonce.encode(),
        version="0.0.1-fictional",
        now=lambda: datetime.now(UTC),
    )
    host.start()
    try:
        await asyncio.wait_for(hub.served.wait(), 5)
        assert hub.socket is not None
        await hub.socket.send(
            compact_json_text({"type": "auth.challenge", "payload": {"nonce": "fictional-nonce"}})
        )
        frame = await asyncio.wait_for(hub.socket.receive(), 5)
    finally:
        await host.stop()

    assert isinstance(frame, TextFrame)
    response = json.loads(frame.text)
    assert response["type"] == "auth.response"
    assert set(INPUT_PURPOSE_FEATURES.values()) <= set(response["payload"]["features"])
