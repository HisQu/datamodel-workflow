"""The test connector's heartbeat. The hub closes a connector it has heard nothing from for
`missed_heartbeats_before_offline` heartbeat intervals (code 1001, `ConnectorHub._receive_loop`),
and a PC's connector sends a heartbeat every interval so that never happens while it lives
(`server_keys.server_host`). A test's fake connector sends nothing while the test works elsewhere,
such as a scripted agent's tool calls over HTTP, which under load can outlast that limit (the
replaced-schema run's lost connector in batch b290, 19 Dec 2026). So the test connector sends a
heartbeat once an interval has passed since it last sent anything, as a PC's connector does,
while the test works elsewhere. It stays silent while the test waits on the socket for a server
frame, so a frame that never comes still ends the wait at the hub's limit, as before
(`acceptance_demo.Demo.next_start`)."""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from typing import TYPE_CHECKING, Final, Self, override

from starlette.testclient import WebSocketTestSession

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from starlette.types import Message

POLL_SECONDS: Final = 0.5
"""How often the heartbeat looks whether an interval has passed; well below any interval."""
STOP_SECONDS: Final = 10.0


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
    session: WebSocketTestSession, interval_seconds: float, heartbeat: Callable[[], str]
) -> Iterator[WebSocketTestSession]:
    """`session`, sending the frame `heartbeat` makes whenever one is due (`BeatingSocket.due`)
    until the block ends."""
    socket = BeatingSocket.adopted(session)
    stopped = threading.Event()

    def beat() -> None:
        while not stopped.wait(POLL_SECONDS):
            if socket.due(interval_seconds):
                socket.send_text(heartbeat())

    beater = threading.Thread(target=beat, name="test-connector-heartbeat", daemon=True)
    beater.start()
    try:
        yield socket
    finally:
        stopped.set()
        beater.join(STOP_SECONDS)
