"""Requests the server makes to its own API, answered in its process (ADR-0037 D1).

The DMW library's loader is an API client (`dmw.seeding`), so the server loads the library
the way any client would, through every route's checks. It runs synchronously in a worker
thread; each request is handed to the application on the server's event loop, with the
lifespan's state, and signed in with the installation's bearer session. Nothing listens on
a port for it, and the token never leaves the process.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final
from urllib.parse import urlencode

if TYPE_CHECKING:
    import threading
    from collections.abc import Mapping

    from starlette.types import ASGIApp, Message, Scope

_LOOPBACK: Final = ("127.0.0.1", 0)
REQUEST_TIMEOUT_SECONDS: Final = 600.0
"""A proposal runs every check on the new model version; a library's first load is long."""


@dataclass(frozen=True, slots=True)
class InProcessResponse:
    status: int
    body: bytes


class InProcessApiStoppedError(RuntimeError):
    """The server is shutting down: no further request is answered."""


@final
class InProcessApi:
    """The server's API, called from a worker thread as the installation."""

    __slots__ = ("_application", "_bearer_token", "_loop", "_state", "_stop")

    def __init__(
        self,
        application: ASGIApp,
        state: Mapping[str, object],
        loop: asyncio.AbstractEventLoop,
        bearer_token: str,
        stop: threading.Event,
    ) -> None:
        self._application = application
        self._state = state
        self._loop = loop
        self._bearer_token = bearer_token
        self._stop = stop

    def send(
        self,
        method: str,
        path: str,
        query: Mapping[str, str],
        body: bytes | None,
        content_type: str | None,
    ) -> InProcessResponse:
        """The response to one request under `/api`. Blocks the calling thread, which must
        not be the event loop's. `InProcessApiStoppedError` once the server shuts down."""
        if self._stop.is_set():
            message = "The server is shutting down."
            raise InProcessApiStoppedError(message)
        call = self._call(method, path, query, body, content_type)
        return asyncio.run_coroutine_threadsafe(call, self._loop).result(REQUEST_TIMEOUT_SECONDS)

    async def _call(
        self,
        method: str,
        path: str,
        query: Mapping[str, str],
        body: bytes | None,
        content_type: str | None,
    ) -> InProcessResponse:
        headers = [
            (b"host", b"127.0.0.1"),
            (b"accept", b"application/json"),
            (b"authorization", f"Bearer {self._bearer_token}".encode()),
        ]
        if content_type is not None:
            headers.append((b"content-type", content_type.encode()))
        payload = body or b""
        headers.append((b"content-length", str(len(payload)).encode()))
        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": urlencode(dict(query)).encode(),
            "root_path": "",
            "headers": headers,
            "client": _LOOPBACK,
            "server": _LOOPBACK,
            # As the server gives each request a copy of the lifespan's state.
            "state": dict(self._state),
        }
        sent = False

        async def receive() -> Message:
            nonlocal sent
            if sent:
                return {"type": "http.disconnect"}
            sent = True
            return {"type": "http.request", "body": payload, "more_body": False}

        status = 0
        chunks: list[bytes] = []

        async def send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = int(message["status"])
            elif message["type"] == "http.response.body":
                chunks.append(bytes(message.get("body", b"")))

        await self._application(scope, receive, send)
        return InProcessResponse(status=status, body=b"".join(chunks))
