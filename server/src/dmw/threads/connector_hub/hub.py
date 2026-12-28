"""The connector hub: the server's end of `dmw-connector/1` (connector-protocol.md, T-8,
T-11).

`serve(socket)` runs one connection: challenge, signed response checked by module A
against `public_origin`, welcome, then every message in order, one at a time. One
connection per connector: a newer one replaces the older (`replaced`, 4409). A connector
counts as offline when its socket closes or stays silent for `missed_heartbeats` intervals.
`serve` pairs each registration with its clean-up, however the connection ends.

Turns go out as `turn.start` only after their record granted the frame (`TurnSender.offer`);
a re-sent `turn.start` keeps its turn ID and attempt, so the connector answers it with the
turn's state instead of starting it again.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final, override

from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ConnectorId, generate_uuid7
from dmw.kernel.keyed_locks import KeyedLocks
from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.connection import ConnectorConnection, SentCancel
from dmw.threads.connector_hub.hub_pc_requests import PcRequests
from dmw.threads.connector_hub.transport import (
    BinaryFrame,
    CloseCode,
    SocketClosed,
    TextFrame,
)
from dmw.threads.protocol.codec import (
    DecodedConnectorMessage,
    RejectedMessage,
    decode_connector_frame,
)
from dmw.threads.protocol.connector_messages import (
    AuthResponseMessage,
    PcRequestAnswerMessage,
)
from dmw.threads.protocol.features import SERVER_FEATURES
from dmw.threads.protocol.server_messages import (
    AgentSessionCloseReason,
    ClosingReason,
    ConnectionWelcome,
    TurnCancelReason,
)
from dmw.threads.protocol.values import format_timestamp
from dmw.threads.services.turns.presence import OnlineConnector

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterator
    from contextlib import AbstractAsyncContextManager
    from datetime import datetime, timedelta

    from dmw.kernel.events import ConnectorRevoked
    from dmw.kernel.ids import ThreadId, TurnId
    from dmw.threads.connector_hub.dispatch import TurnSender
    from dmw.threads.connector_hub.handlers import MessageHandlers
    from dmw.threads.connector_hub.transport import ConnectorSocket, ReceivedFrame
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ConnectorIdentity, SessionTokens
    from dmw.threads.services.turns.presence import ConnectorPresence

_logger: Final = logging.getLogger(__name__)
RECONNECT_AFTER_SHUTDOWN_SECONDS: Final = 5
LEAVING_STALL_SECONDS: Final = 10.0
"""How long a connection's clean-up, which no cancel ends, waits without getting on: a database
that stops answering must not hold a server that shuts down. Each Run told starts it anew."""


@dataclass(frozen=True, slots=True, kw_only=True)
class HubPolicy:
    mcp_endpoint_url: str
    heartbeat_interval_seconds: int
    missed_heartbeats_before_offline: int
    authentication_timeout_seconds: int
    maximum_frame_bytes: int
    supported_protocol_versions: tuple[int, ...]
    dispatch_timeout: timedelta
    host_offline_grace: timedelta
    turn_orphan_timeout: timedelta
    reattach_on_reconnect: bool
    busy_retry_after: timedelta


@final
class ConnectorHub(PcRequests):
    __slots__ = (
        "_connected_listeners",
        "_connections",
        "_handlers",
        "_identity",
        "_lanes",
        "_now",
        "_policy",
        "_presence",
        "_sender",
        "_storage",
        "_tokens",
    )

    def __init__(  # noqa: PLR0913 - every collaborator is injected by keyword
        self,
        *,
        policy: HubPolicy,
        identity: ConnectorIdentity,
        tokens: SessionTokens,
        storage: ThreadsStorage,
        presence: ConnectorPresence,
        now: Callable[[], datetime],
    ) -> None:
        self._policy = policy
        self._identity = identity
        self._tokens = tokens
        self._storage = storage
        self._presence = presence
        self._now = now
        self._connections: dict[ConnectorId, ConnectorConnection] = {}
        self._lanes = KeyedLocks()
        self._connected_listeners: list[Callable[[ConnectorConnection], Awaitable[None]]] = []
        self._handlers: MessageHandlers | None = None
        self._sender: TurnSender | None = None

    def connect(self, handlers: MessageHandlers, sender: TurnSender) -> None:
        self._handlers = handlers
        self._sender = sender

    @property
    def policy(self) -> HubPolicy:
        return self._policy

    @override
    def connection(self, connector_id: ConnectorId) -> ConnectorConnection | None:
        connection = self._connections.get(connector_id)
        return connection if connection is not None and not connection.closed else None

    def on_connected(self, listener: Callable[[ConnectorConnection], Awaitable[None]]) -> None:
        """Call `listener` after each connector authenticated and was welcomed. A failing
        listener is logged; the connection goes on. Register at composition."""
        self._connected_listeners.append(listener)

    def connections(self) -> list[ConnectorConnection]:
        return [connection for connection in self._connections.values() if not connection.closed]

    # ------------------------------------------------------------ serving

    async def serve(self, socket: ConnectorSocket) -> None:
        """Run one connection until it closes. From its registration on, its clean-up runs
        however it ends, a cancel included (threads.md T-8)."""
        authenticated = await self._authenticate(socket)
        if authenticated is None:
            return
        connection, welcome = authenticated
        try:
            await self._register(connection)
            if await connection.send(welcome):
                await self._tell_connected(connection)
                await self._receive_loop(connection)
        except Exception:
            _logger.exception(
                "A connector connection failed",
                extra=log_fields(connector_id=str(connection.connector_id)),
            )
            await connection.close(CloseCode.SERVER_ERROR)
        finally:
            await self._unregister(connection)

    async def _authenticate(
        self, socket: ConnectorSocket
    ) -> tuple[ConnectorConnection, str] | None:
        """The authenticated connection, not registered yet, and its welcome frame; `None` if
        it was refused."""
        now = self._now()
        try:
            nonce, origin = self._identity.issue_challenge()
        except DmwError:
            _logger.warning("A connector could not be challenged; is public_origin set?")
            await socket.close(CloseCode.SERVER_ERROR)
            return None
        versions = list(self._policy.supported_protocol_versions)
        await socket.send(
            outbound.auth_challenge(now, nonce=nonce, origin=origin, versions=versions)
        )
        frame = await self._receive(socket, self._policy.authentication_timeout_seconds)
        decoded = decode_connector_frame(frame.text) if isinstance(frame, TextFrame) else None
        if not (
            isinstance(decoded, DecodedConnectorMessage)
            and isinstance(decoded.message, AuthResponseMessage)
        ):
            await socket.close(CloseCode.AUTHENTICATION)
            return None
        response = decoded.message
        if not set(response.payload.protocol_versions) & set(versions):
            await socket.send(
                outbound.rejected(
                    self._now(),
                    DmwError(
                        ErrorCode.PROTOCOL_VERSION_UNSUPPORTED,
                        "The server and this connector share no protocol version; update it.",
                        details={"server_versions": [str(version) for version in versions]},
                    ),
                    response.message_id,
                )
            )
            await socket.close(CloseCode.VERSION)
            return None
        try:
            identity = await self._identity.authenticate(
                nonce=nonce,
                connector_id=ConnectorId.parse(response.payload.connector_id),
                signature=response.payload.signature,
            )
        except DmwError as error:
            if error.code is ErrorCode.CONNECTOR_REVOKED:
                await socket.send(outbound.revoked(self._now()))
                await socket.close(CloseCode.REVOKED)
            else:
                await socket.send(outbound.rejected(self._now(), error, response.message_id))
                await socket.close(CloseCode.AUTHENTICATION)
            return None
        now = self._now()
        connection = ConnectorConnection(
            socket=socket,
            connection_id=str(generate_uuid7()),
            connector_id=identity.connector_id,
            user_id=identity.user_id,
            opened_at=now,
            last_received_at=now,
            features=frozenset(response.payload.features) & SERVER_FEATURES,
        )
        welcome = outbound.welcome(
            now,
            ConnectionWelcome(
                connection_id=connection.connection_id,
                protocol_version=max(set(response.payload.protocol_versions) & set(versions)),
                user_id=str(identity.user_id),
                heartbeat_interval_seconds=self._policy.heartbeat_interval_seconds,
                missed_heartbeats_before_offline=self._policy.missed_heartbeats_before_offline,
                maximum_frame_bytes=self._policy.maximum_frame_bytes,
                mcp_endpoint_url=self._policy.mcp_endpoint_url,
                features=sorted(connection.features),
                server_time=format_timestamp(now),
            ),
            response.message_id,
        )
        return connection, welcome

    async def _tell_connected(self, connection: ConnectorConnection) -> None:
        _logger.info(
            "A connector connected",
            extra=log_fields(connector_id=str(connection.connector_id)),
        )
        for listener in self._connected_listeners:
            try:
                await listener(connection)
            except Exception:
                _logger.exception(
                    "A connection listener failed",
                    extra=log_fields(connector_id=str(connection.connector_id)),
                )

    async def _receive_loop(self, connection: ConnectorConnection) -> None:
        handlers = self._require_handlers()
        silence = self._policy.heartbeat_interval_seconds * (
            self._policy.missed_heartbeats_before_offline
        )
        while not connection.closed:
            frame = await self._receive(connection.socket, silence)
            if isinstance(frame, SocketClosed):
                return
            if isinstance(frame, BinaryFrame):
                await connection.close(CloseCode.UNREADABLE)
                return
            if len(frame.text.encode()) > self._policy.maximum_frame_bytes:
                await connection.close(CloseCode.FRAME_TOO_LARGE)
                return
            decoded = decode_connector_frame(frame.text)
            if isinstance(decoded, RejectedMessage):
                await connection.send(
                    outbound.error(self._now(), decoded.error, decoded.envelope.message_id)
                )
                continue
            if not isinstance(decoded, DecodedConnectorMessage):
                await connection.close(CloseCode.UNREADABLE)
                return
            connection.last_received_at = self._now()
            self._presence.seen(connection.connector_id, connection.last_received_at)
            message = decoded.message
            if isinstance(message, PcRequestAnswerMessage):
                connection.answered(message)
                continue
            try:
                await handlers.handle(connection, message)
            except DmwError as error:
                await connection.send(outbound.error(self._now(), error, message.message_id))

    async def _receive(self, socket: ConnectorSocket, timeout_seconds: int) -> ReceivedFrame:
        try:
            return await asyncio.wait_for(socket.receive(), timeout=timeout_seconds)
        except TimeoutError:
            await socket.close(CloseCode.GOING_AWAY)
            return SocketClosed()

    # ------------------------------------------------------------ registry

    async def _register(self, connection: ConnectorConnection) -> None:
        previous = self._connections.get(connection.connector_id)
        self._connections[connection.connector_id] = connection
        self._presence.came_online(
            OnlineConnector(
                connector_id=connection.connector_id,
                user_id=connection.user_id,
                connection_id=connection.connection_id,
                since=connection.opened_at,
            )
        )
        if previous is not None and not previous.closed:
            try:
                await previous.send(outbound.closing(self._now(), ClosingReason.REPLACED, None))
            finally:
                await previous.close(CloseCode.REPLACED)

    async def _unregister(self, connection: ConnectorConnection) -> None:
        """End the connection's registration, unless a newer connection replaced it. Offline
        comes first, before anything is awaited. A cancel does not cut short what follows; a
        socket still open closes last, outside that, so one that hangs can be cancelled."""
        try:
            if self._connections.get(connection.connector_id) is connection:
                del self._connections[connection.connector_id]
                self._presence.went_offline(
                    connection.connector_id, connection.connection_id, self._now()
                )
                await finish_despite_cancellation(self._tell_left(connection))
        finally:
            await connection.close(CloseCode.NORMAL)

    async def _tell_left(self, connection: ConnectorConnection) -> None:
        """Store when the connector was last heard from, then tell the Runs it hosted."""
        connector_id = connection.connector_id
        _logger.info("A connector went offline", extra=log_fields(connector_id=str(connector_id)))
        with _failure_logged(connector_id):
            async with asyncio.timeout(LEAVING_STALL_SECONDS):
                await self._storage.reports.mark_seen(connector_id, connection.last_received_at)
        with _failure_logged(connector_id):
            now = asyncio.get_running_loop().time
            async with asyncio.timeout(LEAVING_STALL_SECONDS) as stall:
                await self._require_handlers().connector_left(
                    connector_id, told=lambda: stall.reschedule(now() + LEAVING_STALL_SECONDS)
                )

    # ------------------------------------------------------------ for the services

    async def dispatch_thread(self, thread_id: ThreadId) -> None:
        await self._require_sender().dispatch_thread(thread_id)

    async def accept_turn(self, turn: TurnRecord) -> TurnRecord | None:
        return await self._require_handlers().accept(turn)

    def lane(self, turn_id: TurnId) -> AbstractAsyncContextManager[None]:
        """One turn's delivery lane in this process (threads.md, Turn; Q-3): a record write
        that grants a frame and that frame go out before any later write's frame for the
        same turn, so `turn.cancel` never overtakes the `turn.start` granted before it. Held
        from the write through the frame, around no remote wait, never inside a Thread's
        lock. Several hub processes would need the connector's receipts instead."""
        return self._lanes.held(turn_id)

    async def send_cancel(self, connector_id: ConnectorId, turn_id: TurnId) -> None:
        """Send `turn.cancel` to the connector, if it is connected; sent again until it
        answers (`cancels_unacknowledged`), and again on its next `connector.hello`."""
        connection = self.connection(connector_id)
        if connection is None:
            return
        now = self._now()
        frame, message_id = outbound.turn_cancel(now, str(turn_id), TurnCancelReason.PARTICIPANT)
        connection.cancels_unacknowledged[str(turn_id)] = SentCancel(message_id, now)
        await connection.send(frame)

    async def close_thread_sessions(
        self,
        thread_id: ThreadId,
        reason: AgentSessionCloseReason,
        *,
        on: ConnectorId | None = None,
    ) -> None:
        for session in await self._storage.sessions.active_of_thread(thread_id):
            if on is not None and session.connector_id != on.value:
                continue
            await self._close_session(
                AgentSessionKey(session.session_key), ConnectorId(session.connector_id), reason
            )

    async def close_connector_sessions(
        self, connector_id: ConnectorId, reason: AgentSessionCloseReason
    ) -> None:
        for session in await self._storage.sessions.active_of_connector(connector_id):
            await self._close_session(
                AgentSessionKey(session.session_key), ConnectorId(session.connector_id), reason
            )

    async def _close_session(
        self, key: AgentSessionKey, connector_id: ConnectorId, reason: AgentSessionCloseReason
    ) -> None:
        connection = self.connection(connector_id)
        await self._storage.sessions.close(
            key, reason=reason.value, now=self._now(), delivered=connection is None
        )
        await self._tokens.revoke_session(key)
        if connection is not None:
            await connection.send(outbound.session_close(self._now(), str(key), reason))

    async def on_connector_revoked(self, event: ConnectorRevoked) -> None:
        connection = self.connection(event.connector_id)
        if connection is not None:
            await connection.send(outbound.revoked(self._now()))
            await connection.close(CloseCode.REVOKED)
        await self._tokens.revoke_connector(event.connector_id)
        await self._require_handlers().connector_revoked(event.connector_id)

    async def shut_down(self) -> None:
        for connection in self.connections():
            await connection.send(
                outbound.closing(
                    self._now(), ClosingReason.SERVER_SHUTDOWN, RECONNECT_AFTER_SHUTDOWN_SECONDS
                )
            )
            await connection.close(CloseCode.GOING_AWAY)

    def _require_handlers(self) -> MessageHandlers:
        if self._handlers is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "The hub's message handlers are missing.")
        return self._handlers

    def _require_sender(self) -> TurnSender:
        if self._sender is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "The hub's turn sender is missing.")
        return self._sender


@contextmanager
def _failure_logged(connector_id: ConnectorId) -> Iterator[None]:
    """A step of a clean-up that fails, or stalls, does not keep the next from running."""
    try:
        yield
    except Exception:
        _logger.exception(
            "A step of a connector's clean-up failed",
            extra=log_fields(connector_id=str(connector_id)),
        )
