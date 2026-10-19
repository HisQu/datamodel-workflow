"""The socket a connector connection runs over, as the hub sees it (a port: the API's
WebSocket route adapts the web framework's socket to it)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Protocol


class CloseCode(IntEnum):
    """WebSocket close codes of the protocol (connector-protocol.md, Errors)."""

    NORMAL = 1000
    GOING_AWAY = 1001
    FRAME_TOO_LARGE = 1009
    SERVER_ERROR = 1011
    UNREADABLE = 4400
    AUTHENTICATION = 4401
    REVOKED = 4403
    REPLACED = 4409
    VERSION = 4426


@dataclass(frozen=True, slots=True)
class TextFrame:
    text: str


@dataclass(frozen=True, slots=True)
class BinaryFrame:
    """A protocol error: close 4400."""


@dataclass(frozen=True, slots=True)
class SocketClosed:
    """The peer closed the socket or it broke."""


type ReceivedFrame = TextFrame | BinaryFrame | SocketClosed


class ConnectorSocket(Protocol):
    async def receive(self) -> ReceivedFrame: ...

    async def send(self, text: str) -> None:
        """Send one text frame; raises if the socket is gone."""
        ...

    async def close(self, code: CloseCode) -> None:
        """Close with `code`; does nothing if already closed."""
        ...
