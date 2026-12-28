"""`GET /threads/live`: the browser's WebSocket for Thread updates (threads.md T-15).

Authenticated by the session cookie; the `Origin` header must be an allowed origin,
because a browser cannot send the CSRF header on a WebSocket. The session is checked
again before subscription changes and every `session_recheck_seconds`, even under traffic.
The socket closes with 4401 once it ended, or 4403 when a subscription loses project access,
and with 1013 when the browser fell further behind than its queue holds (`LiveHub`).
Each subscription needs `read_project` in the Thread's project and to read the Run there
(`readable_run`), and a project subscription (Q-62) `read_project` in that project; it lists
only the Runs the person reads, and the recheck closes it with 4403 once it holds one they no
longer read. Writes never go over this socket. No
`from __future__ import annotations`: FastAPI reads the route at runtime.
"""

import asyncio
import contextlib
import logging
from typing import Final
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket
from pydantic import TypeAdapter, ValidationError
from starlette.websockets import WebSocketDisconnect, WebSocketState

from dmw.accounts import Action, Principal, ProjectResource, SecretToken, SessionTransport
from dmw.api.browser_sessions import Door, Outcome, PresentedSession, Turned, enter
from dmw.api.paths import api_path
from dmw.api.resources import ApplicationResources, resources_of
from dmw.api.run_reading import readable_run
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, RequestId, ThreadId
from dmw.kernel.problem_details import problem_details_for
from dmw.kernel.structured_logging import log_fields
from dmw.threads import (
    BrowserToServerMessage,
    LiveConnection,
    LiveErrorMessage,
    Subscribe,
    SubscribeProject,
    Unsubscribe,
    UnsubscribeProject,
    thread_not_found,
)

CLOSE_SESSION_ENDED: Final = 4401
CLOSE_ORIGIN_REFUSED: Final = 4403
CLOSE_FELL_BEHIND: Final = 1013
"""RFC 6455's "try again later": the browser fell behind the live hub and connects again."""
_INSTANCE: Final = api_path("/threads/live")
_MESSAGES: Final = TypeAdapter[BrowserToServerMessage](BrowserToServerMessage)
_logger: Final = logging.getLogger(__name__)

live_router = APIRouter(tags=["threads"])


class _BrowserSocket:
    __slots__ = ("_websocket",)

    def __init__(self, websocket: WebSocket) -> None:
        self._websocket = websocket

    async def send(self, text: str) -> None:
        await self._websocket.send_text(text)

    async def close(self) -> None:
        # A socket the browser or the session check closed first is closed already.
        with contextlib.suppress(WebSocketDisconnect, RuntimeError):
            await self._websocket.close(code=CLOSE_FELL_BEHIND)


def _origin_allowed(websocket: WebSocket, allowed: tuple[str, ...]) -> bool:
    origin = websocket.headers.get("origin")
    if origin is None:
        return False
    if allowed:
        return origin in allowed
    return urlsplit(origin).netloc == websocket.headers.get("host")


def _log_refusal(kind: str) -> None:
    """One line per refused handshake, so they can be counted by `kind`; it names nobody."""
    _logger.info("Live connection refused", extra=log_fields(kind=kind))


async def _admitted(
    websocket: WebSocket, resources: ApplicationResources
) -> PresentedSession | None:
    """The upgrade's session, accepted; or `None`, the upgrade answered as the browser-session
    table says. The socket keeps this token; only its upgrade can meet a replaced cookie."""
    if not _origin_allowed(websocket, resources.threads.settings.live_updates.allowed_origins):
        _log_refusal("origin_refused")
        await websocket.close(code=CLOSE_ORIGIN_REFUSED)
        return None
    try:
        await resources.accounts.ensure_storage_ready()
        await resources.threads.ensure_storage_ready()
        entered = await enter(websocket, resources.accounts, Door.API)
    except DmwError as error:
        # The database is down: the handshake fails, and the browser tries again after a
        # pause, as after any drop.
        _log_refusal(error.code.identifier)
        await websocket.close()
        return None
    if isinstance(entered, Turned):
        _log_refusal(entered.reason)
    if isinstance(entered, Turned) and entered.outcome is Outcome.REFUSE:
        # A browser reads a close code only from an opened socket: accepted to say so, and
        # nothing is subscribed.
        await websocket.accept()
        await websocket.close(code=CLOSE_SESSION_ENDED)
        return None
    if isinstance(entered, Turned):
        # Out of step (a tab of a build from before tags): the handshake fails, which that tab
        # retries, keeping its session while it is offered the reload.
        await websocket.close()
        return None
    await websocket.accept()
    return entered


@live_router.websocket("/threads/live")
async def thread_live(websocket: WebSocket) -> None:
    resources = resources_of(websocket)
    threads = resources.threads
    live_settings = threads.settings.live_updates
    entered = await _admitted(websocket, resources)
    if entered is None:
        return
    session, token = entered.authenticated, entered.token
    principal = session.principal
    connection = threads.live.open(_BrowserSocket(websocket), principal.user_id)
    loop = asyncio.get_running_loop()
    next_recheck = loop.time() + live_settings.session_recheck_seconds
    try:
        while True:
            try:
                message = await asyncio.wait_for(
                    websocket.receive(), timeout=max(0, next_recheck - loop.time())
                )
            except TimeoutError:
                checked_principal = await _recheck(
                    websocket, token, entered.transport, connection, resources
                )
                if checked_principal is None:
                    return
                principal = checked_principal
                next_recheck = loop.time() + live_settings.session_recheck_seconds
                continue
            if message["type"] == "websocket.disconnect":
                return
            text = message.get("text")
            if not isinstance(text, str):
                continue
            # Every client message can change subscriptions; revalidate before handling it.
            checked_principal = await _recheck(
                websocket, token, entered.transport, connection, resources
            )
            if checked_principal is None:
                return
            principal = checked_principal
            await _handle(text, connection, resources, principal)
    finally:
        threads.live.close(connection)
        # A browser that left has disconnected already; only a socket still open both ways
        # is closed here.
        if (
            websocket.application_state is WebSocketState.CONNECTED
            and websocket.client_state is WebSocketState.CONNECTED
        ):
            with contextlib.suppress(WebSocketDisconnect, RuntimeError):
                await websocket.close()


async def _recheck(
    websocket: WebSocket,
    token: SecretToken,
    transport: SessionTransport,
    connection: LiveConnection,
    resources: ApplicationResources,
) -> Principal | None:
    try:
        session = await resources.accounts.sessions.authenticate(token, transport)
    except DmwError:
        await websocket.close(code=CLOSE_SESSION_ENDED)
        return None
    principal = session.principal
    try:
        for thread_id in tuple(connection.subscriptions):
            await _require_readable(resources, principal, thread_id)
        for project_id, sent in tuple(connection.projects.items()):
            await _require_project_readable(resources, principal, project_id)
            runs = await resources.threads.reads.visibility.scope(principal.user_id, (project_id,))
            for listed in tuple(sent):
                if not runs.covers(project_id, ThreadId.parse(listed)):
                    raise thread_not_found(listed)
    except DmwError:
        await websocket.close(code=CLOSE_ORIGIN_REFUSED)
        return None
    return principal


async def _handle(
    text: str, connection: LiveConnection, resources: ApplicationResources, principal: Principal
) -> None:
    try:
        message = _MESSAGES.validate_json(text)
    except ValidationError:
        await _send_error(
            connection,
            DmwError(ErrorCode.MALFORMED_REQUEST, "Send subscribe or unsubscribe messages."),
        )
        return
    match message:
        case Subscribe() | Unsubscribe():
            await _handle_thread(message, connection, resources, principal)
        case SubscribeProject() | UnsubscribeProject():
            await _handle_project(message, connection, resources, principal)


async def _handle_thread(
    message: Subscribe | Unsubscribe,
    connection: LiveConnection,
    resources: ApplicationResources,
    principal: Principal,
) -> None:
    threads = resources.threads
    try:
        thread_id = ThreadId.parse(message.thread_id)
        if isinstance(message, Subscribe):
            await _require_readable(resources, principal, thread_id)
            await threads.live.subscribe(connection, thread_id, message.after_entry)
        else:
            threads.live.unsubscribe(connection, thread_id)
    except DmwError as error:
        await _send_error(connection, error, thread_id=message.thread_id)


async def _handle_project(
    message: SubscribeProject | UnsubscribeProject,
    connection: LiveConnection,
    resources: ApplicationResources,
    principal: Principal,
) -> None:
    threads = resources.threads
    try:
        project_id = ProjectId.parse(message.project_id)
        if isinstance(message, SubscribeProject):
            await _require_project_readable(resources, principal, project_id)
            await threads.live.subscribe_project(connection, project_id, message.limit)
        else:
            threads.live.unsubscribe_project(connection, project_id)
    except DmwError as error:
        await _send_error(connection, error, project_id=message.project_id)


async def _require_project_readable(
    resources: ApplicationResources, principal: Principal, project_id: ProjectId
) -> None:
    """A project the user may not read is reported as not found."""
    if not await resources.accounts.access.can(
        principal, Action.READ_PROJECT, ProjectResource(project_id)
    ):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No project has this ID.",
            details={"resource_kind": "project"},
        )


async def _require_readable(
    resources: ApplicationResources, principal: Principal, thread_id: ThreadId
) -> None:
    """A Thread the user may not read is reported as not found."""
    await readable_run(resources.accounts, resources.threads, principal, thread_id)


async def _send_error(
    connection: LiveConnection,
    error: DmwError,
    *,
    thread_id: str | None = None,
    project_id: str | None = None,
) -> None:
    problem = problem_details_for(error, request_id=RequestId.generate(), instance=_INSTANCE)
    message = LiveErrorMessage(
        type="error", thread_id=thread_id, project_id=project_id, problem=problem
    )
    try:
        await connection.socket.send(message.model_dump_json(by_alias=True))
    except Exception:  # noqa: BLE001 - a broken socket ends in the receive loop
        _logger.debug("A browser socket broke while sending an error")
