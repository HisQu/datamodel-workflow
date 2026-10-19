"""`GET /threads/live`: the browser's WebSocket for Thread updates (threads.md T-15).

Authenticated by the session cookie; the `Origin` header must be an allowed origin,
because a browser cannot send the CSRF header on a WebSocket. The session is checked
again every `session_recheck_seconds`, and the socket closes with 4401 once it ended.
Each subscription needs `read_project` in the Thread's project. Writes never go over
this socket. No `from __future__ import annotations`: FastAPI reads the route at runtime.
"""

import asyncio
import logging
from typing import Final
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket
from pydantic import TypeAdapter, ValidationError
from starlette.websockets import WebSocketState

from dmw.accounts import Action, Principal, ProjectResource, SecretToken, SessionTransport
from dmw.api.resources import ApplicationResources, resources_of
from dmw.kernel.errors import DmwError, ErrorCode, problem_details_for
from dmw.kernel.ids import RequestId, ThreadId
from dmw.threads import (
    BrowserToServerMessage,
    LiveConnection,
    LiveErrorMessage,
    Subscribe,
)

CLOSE_SESSION_ENDED: Final = 4401
CLOSE_ORIGIN_REFUSED: Final = 4403
_INSTANCE: Final = "/threads/live"
_MESSAGES: Final = TypeAdapter[BrowserToServerMessage](BrowserToServerMessage)
_logger: Final = logging.getLogger(__name__)

live_router = APIRouter(tags=["threads"])


class _BrowserSocket:
    __slots__ = ("_websocket",)

    def __init__(self, websocket: WebSocket) -> None:
        self._websocket = websocket

    async def send(self, text: str) -> None:
        await self._websocket.send_text(text)


def _origin_allowed(websocket: WebSocket, allowed: tuple[str, ...]) -> bool:
    origin = websocket.headers.get("origin")
    if origin is None:
        return False
    if allowed:
        return origin in allowed
    return urlsplit(origin).netloc == websocket.headers.get("host")


@live_router.websocket("/threads/live")
async def thread_live(websocket: WebSocket) -> None:
    resources = resources_of(websocket)
    accounts = resources.accounts
    threads = resources.threads
    live_settings = threads.settings.live_updates
    if not _origin_allowed(websocket, live_settings.allowed_origins):
        await websocket.close(code=CLOSE_ORIGIN_REFUSED)
        return
    cookie = websocket.cookies.get(accounts.settings.session_cookie.name)
    if cookie is None:
        await websocket.close(code=CLOSE_SESSION_ENDED)
        return
    token = SecretToken(cookie)
    try:
        await accounts.ensure_storage_ready()
        await threads.ensure_storage_ready()
        session = await accounts.sessions.authenticate(token, SessionTransport.COOKIE)
    except DmwError:
        await websocket.close(code=CLOSE_SESSION_ENDED)
        return
    await websocket.accept()
    principal = session.principal
    connection = threads.live.open(_BrowserSocket(websocket), principal.user_id)
    try:
        while True:
            try:
                message = await asyncio.wait_for(
                    websocket.receive(), timeout=live_settings.session_recheck_seconds
                )
            except TimeoutError:
                try:
                    await accounts.sessions.authenticate(token, SessionTransport.COOKIE)
                except DmwError:
                    await websocket.close(code=CLOSE_SESSION_ENDED)
                    return
                continue
            if message["type"] == "websocket.disconnect":
                return
            text = message.get("text")
            if not isinstance(text, str):
                continue
            await _handle(text, connection, resources, principal)
    finally:
        threads.live.close(connection)
        if websocket.application_state is WebSocketState.CONNECTED:
            await websocket.close()


async def _handle(
    text: str, connection: LiveConnection, resources: ApplicationResources, principal: Principal
) -> None:
    threads = resources.threads
    try:
        message = _MESSAGES.validate_json(text)
    except ValidationError:
        await _send_error(
            connection,
            None,
            DmwError(ErrorCode.MALFORMED_REQUEST, "Send subscribe or unsubscribe messages."),
        )
        return
    thread_id_text = message.thread_id
    try:
        thread_id = ThreadId.parse(thread_id_text)
        if isinstance(message, Subscribe):
            await _require_readable(resources, principal, thread_id)
            await threads.live.subscribe(connection, thread_id, message.after_entry)
        else:
            threads.live.unsubscribe(connection, thread_id)
    except DmwError as error:
        await _send_error(connection, thread_id_text, error)


async def _require_readable(
    resources: ApplicationResources, principal: Principal, thread_id: ThreadId
) -> None:
    """A Thread the user may not read is reported as not found."""
    record = await resources.threads.reads.record(thread_id)
    if not await resources.accounts.access.can(
        principal, Action.READ_PROJECT, ProjectResource(record.project_id)
    ):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No Thread has this ID.",
            details={"resource_kind": "thread"},
        )


async def _send_error(connection: LiveConnection, thread_id: str | None, error: DmwError) -> None:
    problem = problem_details_for(error, request_id=RequestId.generate(), instance=_INSTANCE)
    try:
        await connection.socket.send(
            LiveErrorMessage(type="error", thread_id=thread_id, problem=problem).model_dump_json(
                by_alias=True
            )
        )
    except Exception:  # noqa: BLE001 - a broken socket ends in the receive loop
        _logger.debug("A browser socket broke while sending an error")
