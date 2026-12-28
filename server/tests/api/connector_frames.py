"""The test connector's frames (`dmw-connector/1`): what it sends, how it waits for an answer,
and its heartbeat. `threads_setup.connected_connector` opens its socket.

The hub closes a connector it has heard nothing from for `missed_heartbeats_before_offline`
heartbeat intervals (code 1001, `ConnectorHub._receive_loop`), and a PC's connector sends a
heartbeat every interval so that never happens while it lives (`server_keys.server_host`). A
test's fake connector sent nothing while the test worked elsewhere, such as a scripted agent's
tool calls over HTTP, which under load outlasted that limit (the replaced-schema run's lost
connector in batch b290, 19 Dec 2026). So the test connector sends a heartbeat once an interval
has passed since it last sent anything, while the test works elsewhere. It stays silent while
the test waits on the socket for a server frame, so a frame that never comes still ends the wait
at the hub's limit, as before (`acceptance_demo.Demo.next_start`)."""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from typing import TYPE_CHECKING, Final, Self, override

import anyio
from starlette.testclient import WebSocketTestSession

from dmw.kernel.ids import generate_uuid7
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from pydantic import JsonValue
    from starlette.types import Message, Receive, Scope, Send

POLL_SECONDS: Final = 0.5
"""How often the heartbeat looks whether one is due; well below any interval."""
STOP_SECONDS: Final = 10.0
LEFT_WITHIN_SECONDS: Final = 120.0
"""How long the server may take over a closed connection: a guard against a hang, no measure."""


def message(
    message_type: str, payload: dict[str, JsonValue], *, message_id: str | None = None
) -> str:
    return compact_json_text(
        {
            "protocol": "dmw-connector/1",
            "message_id": message_id or str(generate_uuid7()),
            "type": message_type,
            "sent_at": "2026-10-19T12:00:00.000Z",
            "in_reply_to": None,
            "payload": payload,
        }
    )


def heartbeat(running_turn_ids: Sequence[str] = (), *, message_id: str | None = None) -> str:
    running: list[JsonValue] = list(running_turn_ids)
    beat: dict[str, JsonValue] = {"running_turn_ids": running, "free_turn_slots": None}
    return message("heartbeat", beat, message_id=message_id)


def receive_until(session: WebSocketTestSession, message_type: str) -> dict[str, JsonValue]:
    while True:
        received: dict[str, JsonValue] = session.receive_json()
        if received["type"] == message_type:
            return received


def heard(session: WebSocketTestSession, running_turn_ids: Sequence[str] = ()) -> None:
    """Return once the server has handled every frame sent before: the hub handles a
    connection's frames in order, so the answer to a heartbeat sent now comes only then. It
    waits for that heartbeat's own answer, not one the connector's heartbeat had asked for."""
    heartbeat_id = str(generate_uuid7())
    session.send_text(heartbeat(running_turn_ids, message_id=heartbeat_id))
    while receive_until(session, "heartbeat.ack")["in_reply_to"] != heartbeat_id:
        pass


def served(session: WebSocketTestSession) -> threading.Event:
    """Set once the server is done with `session`'s connection; asked before it is entered.

    Leaving a test socket sends the disconnect and at once cancels the server's handler, which a
    real server does not do. A handler still at work then never marked its connector offline
    (`ConnectorHub._unregister`), so the server counted it online for good. A connector that
    leaves waits for this first (`threads_setup.connected_connector`)."""
    done = threading.Event()
    app = session.app

    async def serving(scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await app(scope, receive, send)
        finally:
            done.set()

    session.app = serving
    return done


class BeatingSocket(WebSocketTestSession):
    """A connected test socket that knows when the test last sent on it and whether the test
    waits on it now; only `adopted` makes one."""

    _last_sent: float
    _waiting: threading.Event

    @classmethod
    def adopted(cls, session: WebSocketTestSession) -> Self:
        """`session`, entered already, as a beating socket."""
        session.__class__ = cls
        assert isinstance(session, cls)
        session.watch()
        return session

    def watch(self) -> None:
        """Start knowing: nothing sent yet, and no wait."""
        self._last_sent = time.monotonic()
        self._waiting = threading.Event()

    @override
    def send(self, message: Message) -> None:
        super().send(message)
        self._last_sent = time.monotonic()

    @override
    def receive(self) -> Message:
        self._waiting.set()
        try:
            return super().receive()
        finally:
            self._waiting.clear()

    def due(self, interval_seconds: float) -> bool:
        """Whether a heartbeat is due: the test isn't waiting on the socket, and an interval has
        passed since anything was sent on it."""
        quiet = time.monotonic() - self._last_sent >= interval_seconds
        return quiet and not self._waiting.is_set()


@contextmanager
def beating(
    session: WebSocketTestSession, interval_seconds: float
) -> Iterator[WebSocketTestSession]:
    """`session`, sending a heartbeat whenever one is due (`BeatingSocket.due`) until the block
    ends."""
    socket = BeatingSocket.adopted(session)
    stopped = threading.Event()

    def beat() -> None:
        while not stopped.wait(POLL_SECONDS):
            if socket.due(interval_seconds):
                try:
                    socket.send_text(heartbeat())
                except (anyio.ClosedResourceError, anyio.BrokenResourceError):
                    return  # the server's app ended, and with it the socket's streams

    beater = threading.Thread(target=beat, name="test-connector-heartbeat", daemon=True)
    beater.start()
    try:
        yield socket
    finally:
        stopped.set()
        beater.join(STOP_SECONDS)
