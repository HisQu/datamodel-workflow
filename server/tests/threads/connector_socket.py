"""The fictional connector socket and condition waits used by Thread tests."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Final

from dmw.kernel.ids import generate_uuid7
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import BinaryFrame, SocketClosed, TextFrame
from tests.threads.waiting import CONDITION_TIMEOUT_SECONDS, wait_until

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.threads import CloseCode, ReceivedFrame

_ANSWERS: Final = {
    "turn.accepted": "turn.start",
    "turn.rejected": "turn.start",
    "turn.status": "turn.start",
    "turn.cancel.ack": "turn.cancel",
}
"""Connector frames that answer a server frame about the same turn (connector-protocol.md)."""


class FakeConnectorSocket:
    """The hub's socket port, driven by a test: frames in through a queue, out to a list."""

    def __init__(self) -> None:
        self.inbound: asyncio.Queue[ReceivedFrame] = asyncio.Queue()
        self.sent: list[dict[str, JsonValue]] = []
        self.closed_with: CloseCode | None = None
        self._new_message = asyncio.Event()
        self._handled = asyncio.Event()

    async def receive(self) -> ReceivedFrame:
        if self.closed_with is not None:
            return SocketClosed()
        if self.inbound.empty():
            # The hub handles one frame at a time: asking for the next with none left
            # means it has finished every frame pushed so far.
            self._handled.set()
        return await self.inbound.get()

    async def send(self, text: str) -> None:
        if self.closed_with is not None:
            message = "socket closed"
            raise ConnectionError(message)
        self.sent.append(json.loads(text))
        self._new_message.set()

    async def close(self, code: CloseCode) -> None:
        if self.closed_with is None:
            self.closed_with = code
            self.inbound.put_nowait(SocketClosed())
        self._new_message.set()

    def push(
        self, message_type: str, payload: Mapping[str, object], in_reply_to: str | None = None
    ) -> str:
        """Push a frame from the connector. An answer to a turn's frame answers the newest one
        sent for that turn unless `in_reply_to` names another, as a connector does."""
        answered = _ANSWERS.get(message_type)
        if in_reply_to is None and answered is not None:
            in_reply_to = self._newest(answered, payload.get("turn_id"))
        message_id = str(generate_uuid7())
        self._handled.clear()
        self.inbound.put_nowait(
            TextFrame(
                compact_json_text(
                    {
                        "protocol": "dmw-connector/1",
                        "message_id": message_id,
                        "type": message_type,
                        "sent_at": "2026-10-19T12:00:00.000Z",
                        "in_reply_to": in_reply_to,
                        "payload": payload,
                    }
                )
            )
        )
        return message_id

    def push_binary(self) -> None:
        self._handled.clear()
        self.inbound.put_nowait(BinaryFrame())

    def of_type(self, message_type: str) -> list[dict[str, JsonValue]]:
        return [message for message in self.sent if message["type"] == message_type]

    def _newest(self, message_type: str, turn_id: object) -> str | None:
        for message in reversed(self.of_type(message_type)):
            payload = message["payload"]
            if isinstance(payload, dict) and payload.get("turn_id") == turn_id:
                return str(message["message_id"])
        return None

    async def wait_for(
        self,
        message_type: str,
        count: int = 1,
        within: float = CONDITION_TIMEOUT_SECONDS,
        *,
        in_reply_to: str | None = None,
    ) -> None:
        async def received() -> bool | None:
            messages = self.of_type(message_type)
            if in_reply_to is not None:
                messages = [
                    message for message in messages if message.get("in_reply_to") == in_reply_to
                ]
            if len(messages) >= count:
                return True
            if self.closed_with is not None:
                message = f"Socket closed before {count} {message_type} frame(s)."
                raise AssertionError(message)
            return None

        await wait_until(
            received, f"{count} {message_type} frame(s)", within=within, changed=self._new_message
        )

    async def until_handled(self, within: float = CONDITION_TIMEOUT_SECONDS) -> None:
        """Wait until the hub has handled every frame pushed so far."""

        async def handled() -> bool | None:
            return True if self._handled.is_set() else None

        await wait_until(handled, "the hub to handle all pushed frames", within=within)
