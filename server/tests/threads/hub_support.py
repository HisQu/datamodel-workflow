"""Connecting a fake connector to the hub of a test world."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from dmw.threads import CloseCode
from tests.threads.fictional_threads import capability_report
from tests.threads.support import VALID_SIGNATURE, FakeConnectorSocket

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pydantic import JsonValue

    from dmw.kernel.ids import ConnectorId
    from tests.threads.support import World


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
            "features": features or [],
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
