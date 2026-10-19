"""`GET /connectors/live`: the connectors' WebSocket (connector-protocol.md, Transport).

Only the subprotocol `dmw-connector.v1` is accepted. Everything after the upgrade, from
the challenge on, is the connector hub's (module C); this route adapts the framework's
socket to the hub's port. No `from __future__ import annotations`: FastAPI reads the route
at runtime.
"""

from typing import Final

from fastapi import APIRouter, WebSocket
from starlette.websockets import WebSocketDisconnect, WebSocketState

from dmw.api.resources import resources_of
from dmw.threads import (
    WEBSOCKET_SUBPROTOCOL,
    BinaryFrame,
    CloseCode,
    ReceivedFrame,
    SocketClosed,
    TextFrame,
)

CLOSE_POLICY_VIOLATION: Final = 1008

connector_socket_router = APIRouter(tags=["connectors"])


class _StarletteConnectorSocket:
    __slots__ = ("_websocket",)

    def __init__(self, websocket: WebSocket) -> None:
        self._websocket = websocket

    async def receive(self) -> ReceivedFrame:
        try:
            message = await self._websocket.receive()
        except (WebSocketDisconnect, RuntimeError):
            return SocketClosed()
        if message["type"] == "websocket.disconnect":
            return SocketClosed()
        text = message.get("text")
        if isinstance(text, str):
            return TextFrame(text)
        return BinaryFrame()

    async def send(self, text: str) -> None:
        await self._websocket.send_text(text)

    async def close(self, code: CloseCode) -> None:
        if self._websocket.application_state is WebSocketState.CONNECTED:
            await self._websocket.close(code=int(code))


@connector_socket_router.websocket("/connectors/live")
async def connector_live(websocket: WebSocket) -> None:
    if WEBSOCKET_SUBPROTOCOL not in websocket.scope.get("subprotocols", []):
        await websocket.close(code=CLOSE_POLICY_VIOLATION)
        return
    resources = resources_of(websocket)
    await resources.threads.ensure_storage_ready()
    await websocket.accept(subprotocol=WEBSOCKET_SUBPROTOCOL)
    await resources.threads.connector_hub.serve(_StarletteConnectorSocket(websocket))
