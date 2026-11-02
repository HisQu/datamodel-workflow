"""One user's server host: a connector served inside the server process (PR-1).

It connects to the connector hub over an in-process socket and speaks the connector
protocol as any connector does: it signs the hub's challenge with its device key, sends
its hello with its capability report, keeps the heartbeat, and answers `turn.start`,
`turn.cancel` and `agent_session.close`. So the hub, hosting, dispatch, MCP tokens,
results and presence treat it like a PC's connector, and nothing in them changes. It runs
only API-key turns on server keys; it offers no agents and no tool runtime.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import ConnectorId, generate_uuid7
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub.transport import CloseCode, SocketClosed, TextFrame
from dmw.threads.protocol.turns import INPUT_PURPOSE_FEATURES, TurnStart
from dmw.threads.protocol.values import format_timestamp

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.connector_hub.transport import ReceivedFrame
    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.server_keys.device_keys import DeviceKey
    from dmw.threads.server_keys.turns import ServerTurnRunner

_logger: Final = logging.getLogger(__name__)
PROTOCOL: Final = "dmw-connector/1"
_ENDING_MESSAGES: Final = frozenset(
    {"connector.revoked", "connection.closing", "connection.rejected"}
)


@dataclass(frozen=True, slots=True)
class _HostedTurn:
    """A turn the host runs. A cancel sets `cancel`, as often as it comes; the task itself is
    never cancelled, so nothing cuts its settlement or its result short (connector.md CN-11:
    the request is aborted)."""

    task: asyncio.Task[None]
    cancel: asyncio.Event


@final
class InProcessSocket:
    """The hub's socket port, with the server host at its other end."""

    __slots__ = ("_closed", "_host", "_inbound")

    def __init__(self, host: ServerHost) -> None:
        self._host = host
        self._inbound: asyncio.Queue[ReceivedFrame] = asyncio.Queue()
        self._closed = False

    async def receive(self) -> ReceivedFrame:
        if self._closed:
            return SocketClosed()
        return await self._inbound.get()

    async def send(self, text: str) -> None:
        if self._closed:
            message = "The server host's socket is closed."
            raise ConnectionError(message)
        self._host.received(json.loads(text))

    async def close(self, code: CloseCode) -> None:
        del code
        if not self._closed:
            self._closed = True
            self._inbound.put_nowait(SocketClosed())
            self._host.socket_closed()

    def deliver(self, text: str) -> None:
        if not self._closed:
            self._inbound.put_nowait(TextFrame(text))


@final
class ServerHost:
    __slots__ = (
        "_authentication_message",
        "_closed",
        "_device_key",
        "_heartbeat",
        "_hub",
        "_now",
        "_report",
        "_reported",
        "_runner",
        "_serving",
        "_socket",
        "_tasks",
        "_turns",
        "_version",
        "connector_id",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        connector_id: ConnectorId,
        device_key: DeviceKey,
        hub: ConnectorHub,
        runner: ServerTurnRunner,
        report: Callable[[], CapabilityReport],
        authentication_message: Callable[[ConnectorId, str], bytes],
        version: str,
        now: Callable[[], datetime],
    ) -> None:
        self.connector_id = connector_id
        self._device_key = device_key
        self._hub = hub
        self._runner = runner
        self._report = report
        self._reported: JsonValue = None
        self._authentication_message = authentication_message
        self._version = version
        self._now = now
        self._socket = InProcessSocket(self)
        self._serving: asyncio.Task[None] | None = None
        self._heartbeat: asyncio.Task[None] | None = None
        self._turns: dict[str, _HostedTurn] = {}
        self._tasks: set[asyncio.Task[None]] = set()
        self._closed = asyncio.Event()

    @property
    def online(self) -> bool:
        return self._serving is not None and not self._closed.is_set()

    def start(self) -> None:
        self._serving = asyncio.create_task(self._hub.serve(self._socket))

    async def stop(self) -> None:
        for hosted in self._turns.values():
            hosted.cancel.set()
        await self._socket.close(CloseCode.NORMAL)
        if self._serving is not None:
            with contextlib.suppress(asyncio.CancelledError, TimeoutError):
                await asyncio.wait_for(self._serving, 5)

    async def report_changed(self) -> None:
        """Report the routes again if the keys or the grant changed them."""
        previous = self._reported
        report = self._report_payload()
        if report != previous:
            await self._send("capabilities.changed", {"report": report})

    # ------------------------------------------------------------ from the hub

    def received(self, message: dict[str, JsonValue]) -> None:
        task = asyncio.ensure_future(self._handle(message))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def socket_closed(self) -> None:
        self._closed.set()
        if self._heartbeat is not None:
            self._heartbeat.cancel()

    async def _handle(self, message: dict[str, JsonValue]) -> None:
        message_type = message.get("type")
        payload = message.get("payload")
        payload = payload if isinstance(payload, dict) else {}
        try:
            match message_type:
                case "auth.challenge":
                    await self._answer_challenge(str(payload["nonce"]))
                case "connection.welcome":
                    await self._send(
                        "connector.hello",
                        {
                            "report": self._report_payload(),
                            "running_turns": [],
                            "live_agent_sessions": [*self._runner.live_sessions],
                            "pending_result_turn_ids": [],
                        },
                    )
                    self._heartbeat = asyncio.create_task(
                        self._beat(int(str(payload["heartbeat_interval_seconds"])))
                    )
                case "capabilities.refresh":
                    await self.report_changed()
                case "turn.start":
                    self._start(TurnStart.model_validate(payload), str(message.get("message_id")))
                case "turn.cancel":
                    await self._cancel(str(payload["turn_id"]), str(message.get("message_id")))
                case "agent_session.close":
                    key = str(payload["session_key"])
                    self._runner.close_session(key)
                    await self._send(
                        "agent_session.closed",
                        {"session_key": key, "reason": "closed_by_server"},
                    )
                case _ if message_type in _ENDING_MESSAGES:
                    await self._socket.close(CloseCode.NORMAL)
                case _:
                    pass
        except Exception:
            _logger.exception(
                "A server host could not handle a message",
                extra=log_fields(connector_id=str(self.connector_id)),
            )

    async def _answer_challenge(self, nonce: str) -> None:
        signature = self._device_key.sign(self._authentication_message(self.connector_id, nonce))
        await self._send(
            "auth.response",
            {
                "connector_id": str(self.connector_id),
                "signature": signature,
                "connector_version": self._version,
                "protocol_versions": [1],
                # Of the server's own release, it takes every input purpose the server sends
                # (`_turn_messages`); it runs no tools (ADR-0015).
                "features": [*sorted(set(INPUT_PURPOSE_FEATURES.values()))],
            },
        )

    def _start(self, turn: TurnStart, message_id: str) -> None:
        cancel = asyncio.Event()
        task = asyncio.create_task(self._run(turn, message_id, cancel))
        self._turns[turn.turn_id] = _HostedTurn(task, cancel)

    async def _run(self, turn: TurnStart, message_id: str, cancel: asyncio.Event) -> None:
        try:
            await self._runner.run(turn, message_id=message_id, channel=self, cancel=cancel)
        finally:
            self._turns.pop(turn.turn_id, None)

    async def _cancel(self, turn_id: str, message_id: str) -> None:
        hosted = self._turns.get(turn_id)
        running = hosted is not None and not hosted.task.done()
        acknowledged: dict[str, JsonValue] = {
            "turn_id": turn_id,
            "state": "cancelling" if running else "already_finished",
        }
        await self._send("turn.cancel.ack", acknowledged, in_reply_to=message_id)
        if hosted is not None:
            hosted.cancel.set()

    async def _beat(self, interval_seconds: int) -> None:
        while not self._closed.is_set():
            await asyncio.sleep(interval_seconds)
            await self._send(
                "heartbeat",
                {"running_turn_ids": list(self._turns), "free_turn_slots": self._free_slots()},
            )

    # ------------------------------------------------------------ to the hub

    async def send(
        self, message_type: str, payload: dict[str, JsonValue], *, in_reply_to: str | None = None
    ) -> None:
        """A turn's messages (`TurnChannel`)."""
        await self._send(message_type, payload, in_reply_to=in_reply_to)

    async def _send(
        self, message_type: str, payload: dict[str, JsonValue], *, in_reply_to: str | None = None
    ) -> None:
        self._socket.deliver(
            compact_json_text(
                {
                    "protocol": PROTOCOL,
                    "message_id": str(generate_uuid7()),
                    "type": message_type,
                    "sent_at": format_timestamp(self._now()),
                    "in_reply_to": in_reply_to,
                    "payload": payload,
                }
            )
        )

    def _report_payload(self) -> JsonValue:
        """The current report, remembered as the one the hub has."""
        self._reported = self._report().model_dump(mode="json", by_alias=True)
        return self._reported

    def _free_slots(self) -> int | None:
        limit = self._report().maximum_concurrent_turns
        return None if limit is None else max(0, limit - len(self._turns))
