"""The connector hub: the server's end of `dmw-connector/1` (connector-protocol.md, T-8,
T-11).

`serve(socket)` runs one connection: challenge, signed response checked by module A
against `public_origin`, welcome, then every message in order, one at a time. One
connection per connector: a newer one replaces the older (`replaced`, 4409). A connector
counts as offline when its socket closes or stays silent for `missed_heartbeats` intervals.

Turns go out as `turn.start` only after their record moved to `dispatched` (the commit
point of a dispatch); a re-sent `turn.start` keeps its turn ID and attempt, so the
connector answers it with the turn's state instead of starting it again.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ConnectorId, TurnId, generate_uuid7
from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.connection import ConnectorConnection
from dmw.threads.connector_hub.transport import (
    BinaryFrame,
    CloseCode,
    SocketClosed,
    TextFrame,
)
from dmw.threads.protocol.agent_sign_in_messages import AGENT_SIGN_IN_FEATURE
from dmw.threads.protocol.codec import (
    DecodedConnectorMessage,
    RejectedMessage,
    decode_connector_frame,
)
from dmw.threads.protocol.connector_messages import (
    AgentSignInStartedMessage,
    AuthResponseMessage,
    PageOpenedMessage,
    ToolApprovalAnsweredMessage,
)
from dmw.threads.protocol.page_messages import PAGES_FEATURE
from dmw.threads.protocol.server_messages import (
    AgentSessionCloseReason,
    ClosingReason,
    ConnectionWelcome,
    TurnCancelReason,
)
from dmw.threads.protocol.tool_approval_messages import (
    TOOL_APPROVALS_FEATURE,
    ToolApprovalOutcome,
)
from dmw.threads.protocol.tool_turns import (
    SOURCE_INPUTS_FEATURE,
    SOURCE_VERSIONS_FEATURE,
    STATEMENT_UNITS_FEATURE,
    TOOL_RUNS_FEATURE,
    TOOL_RUNS_IN_TURN_FEATURE,
)
from dmw.threads.protocol.values import format_timestamp
from dmw.threads.protocol.workspace_messages import WORKSPACES_FEATURE
from dmw.threads.services.turns.presence import OnlineConnector

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime, timedelta

    from dmw.kernel.events import ConnectorRevoked
    from dmw.kernel.ids import ThreadId
    from dmw.threads.connector_hub.dispatch import TurnSender
    from dmw.threads.connector_hub.handlers import MessageHandlers
    from dmw.threads.connector_hub.pc_requests import PcRequestUnanswered
    from dmw.threads.connector_hub.transport import ConnectorSocket, ReceivedFrame
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.ports import ConnectorIdentity, SessionTokens
    from dmw.threads.protocol.agent_sign_in_messages import AgentSignInStart
    from dmw.threads.protocol.page_messages import PageOpening, PageSection
    from dmw.threads.protocol.tool_approval_messages import ToolApprovalAnswer
    from dmw.threads.protocol.workspace_messages import (
        WorkspaceChanged,
        WorkspaceSourceMoved,
    )
    from dmw.threads.services.turns.presence import ConnectorPresence

_logger: Final = logging.getLogger(__name__)
RECONNECT_AFTER_SHUTDOWN_SECONDS: Final = 5
SERVER_FEATURES: Final = frozenset(
    {
        TOOL_RUNS_FEATURE,
        TOOL_RUNS_IN_TURN_FEATURE,
        SOURCE_INPUTS_FEATURE,
        SOURCE_VERSIONS_FEATURE,
        STATEMENT_UNITS_FEATURE,
        WORKSPACES_FEATURE,
        PAGES_FEATURE,
        AGENT_SIGN_IN_FEATURE,
        TOOL_APPROVALS_FEATURE,
    }
)
"""Features this server speaks; a connection agrees to those both sides list."""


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
class ConnectorHub:
    __slots__ = (
        "_connected_listeners",
        "_connections",
        "_handlers",
        "_identity",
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
        self._connected_listeners: list[Callable[[ConnectorConnection], Awaitable[None]]] = []
        self._handlers: MessageHandlers | None = None
        self._sender: TurnSender | None = None

    def connect(self, handlers: MessageHandlers, sender: TurnSender) -> None:
        self._handlers = handlers
        self._sender = sender

    @property
    def policy(self) -> HubPolicy:
        return self._policy

    def connection(self, connector_id: ConnectorId) -> ConnectorConnection | None:
        connection = self._connections.get(connector_id)
        return connection if connection is not None and not connection.closed else None

    def on_connected(self, listener: Callable[[ConnectorConnection], Awaitable[None]]) -> None:
        """Call `listener` after each connector authenticated and was welcomed. A failing
        listener is logged; the connection goes on. Register at composition."""
        self._connected_listeners.append(listener)

    async def push_workspace_changed(
        self, connection: ConnectorConnection, payload: WorkspaceChanged
    ) -> bool:
        """Tell a connector about a workspace; False if it did not agree to `workspaces/1`
        or its socket is gone."""
        if WORKSPACES_FEATURE not in connection.features:
            return False
        return await connection.send(outbound.workspace_changed(self._now(), payload))

    async def push_workspace_source_moved(
        self, connection: ConnectorConnection, payload: WorkspaceSourceMoved
    ) -> bool:
        if WORKSPACES_FEATURE not in connection.features:
            return False
        return await connection.send(outbound.workspace_source_moved(self._now(), payload))

    async def push_capabilities_refresh(
        self, connector_id: ConnectorId, agent_id: str | None
    ) -> bool:
        """Ask a connected connector to read its agents' models and catalogues and the API
        listings again (capabilities.md, D17); it sends a new report when done. False when
        it is not connected."""
        connection = self.connection(connector_id)
        if connection is None:
            return False
        return await connection.send(outbound.capabilities_refresh(self._now(), agent_id))

    async def open_page(
        self, connector_id: ConnectorId, section: PageSection
    ) -> PageOpening | PcRequestUnanswered:
        """Ask a connected connector to open its own page on its PC at `section`, signed in
        with a link only it makes (F85), and wait for its answer. Raises `connector_offline`
        when it is not connected."""
        connection = self._connected(connector_id)
        frame, message_id = outbound.page_open(self._now(), section)
        return await connection.page_openings.ask(
            connection, feature=PAGES_FEATURE, frame=frame, message_id=message_id
        )

    async def start_agent_sign_in(
        self, connector_id: ConnectorId, agent_id: str
    ) -> AgentSignInStart | PcRequestUnanswered:
        """Ask a connected connector to start one agent's own login on its PC (F122), and
        wait for its answer. Only the person there completes it. Raises `connector_offline`
        when it is not connected."""
        connection = self._connected(connector_id)
        frame, message_id = outbound.agent_sign_in_start(self._now(), agent_id)
        return await connection.sign_in_starts.ask(
            connection, feature=AGENT_SIGN_IN_FEATURE, frame=frame, message_id=message_id
        )

    async def answer_tool_approval(
        self, turn: TurnRecord, answer: ToolApprovalAnswer
    ) -> ToolApprovalOutcome | PcRequestUnanswered:
        """Relay the PC owner's answer in the web app to the connector that holds the request
        `turn` waits on (connector.md TA-6), and wait for what it made of it. The connector
        decides; nothing is recorded here. Once it recorded the answer, the turn is sent again
        at once instead of after the retry pause. Raises `connector_offline` when the turn's
        connector is not connected."""
        if turn.connector_id is None:
            raise DmwError(ErrorCode.CONNECTOR_OFFLINE, "The turn was not sent to a connector.")
        connection = self._connected(turn.connector_id)
        frame, message_id = outbound.tool_approval_answer(self._now(), answer)
        outcome = await connection.tool_approval_answers.ask(
            connection, feature=TOOL_APPROVALS_FEATURE, frame=frame, message_id=message_id
        )
        if outcome is ToolApprovalOutcome.RECORDED:
            self._require_sender().hold_back(turn.turn_id, self._now())
            await self.dispatch_thread(turn.thread_id)
        return outcome

    def _connected(self, connector_id: ConnectorId) -> ConnectorConnection:
        connection = self.connection(connector_id)
        if connection is None:
            raise DmwError(ErrorCode.CONNECTOR_OFFLINE, "The connector is not connected now.")
        return connection

    def connections(self) -> list[ConnectorConnection]:
        return [connection for connection in self._connections.values() if not connection.closed]

    # ------------------------------------------------------------ serving

    async def serve(self, socket: ConnectorSocket) -> None:
        """Run one connection until it closes."""
        connection = await self._authenticate(socket)
        if connection is None:
            return
        try:
            await self._receive_loop(connection)
        except Exception:
            _logger.exception(
                "A connector connection failed",
                extra=log_fields(connector_id=str(connection.connector_id)),
            )
            await connection.close(CloseCode.SERVER_ERROR)
        finally:
            await self._unregister(connection)

    async def _authenticate(self, socket: ConnectorSocket) -> ConnectorConnection | None:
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
        await self._register(connection)
        await connection.send(
            outbound.welcome(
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
        )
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
        return connection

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
            if isinstance(message, PageOpenedMessage):
                connection.page_openings.answered(message.in_reply_to, message.payload.outcome)
                continue
            if isinstance(message, AgentSignInStartedMessage):
                connection.sign_in_starts.answered(message.in_reply_to, message.payload.outcome)
                continue
            if isinstance(message, ToolApprovalAnsweredMessage):
                connection.tool_approval_answers.answered(
                    message.in_reply_to, message.payload.outcome
                )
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
            await previous.send(outbound.closing(self._now(), ClosingReason.REPLACED, None))
            await previous.close(CloseCode.REPLACED)

    async def _unregister(self, connection: ConnectorConnection) -> None:
        await connection.close(CloseCode.NORMAL)
        if self._connections.get(connection.connector_id) is connection:
            del self._connections[connection.connector_id]
            self._presence.went_offline(
                connection.connector_id, connection.connection_id, self._now()
            )
            await self._storage.reports.mark_seen(
                connection.connector_id, connection.last_received_at
            )
            _logger.info(
                "A connector went offline",
                extra=log_fields(connector_id=str(connection.connector_id)),
            )
            await self._require_handlers().connector_left(connection.connector_id)

    # ------------------------------------------------------------ for the services

    async def dispatch_thread(self, thread_id: ThreadId) -> None:
        await self._require_sender().dispatch_thread(thread_id)

    async def accept_turn(self, turn: TurnRecord) -> TurnRecord | None:
        return await self._require_handlers().accept(turn)

    async def cancel_turn(self, turn: TurnRecord) -> None:
        if turn.connector_id is None:
            return
        connection = self.connection(turn.connector_id)
        if connection is None:
            return
        connection.cancels_unacknowledged[str(turn.turn_id)] = self._now()
        await connection.send(
            outbound.turn_cancel(self._now(), str(turn.turn_id), TurnCancelReason.PARTICIPANT)
        )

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

    async def send_cancel_again(self, connection: ConnectorConnection, turn_id: TurnId) -> None:
        connection.cancels_unacknowledged[str(turn_id)] = self._now()
        await connection.send(
            outbound.turn_cancel(self._now(), str(turn_id), TurnCancelReason.PARTICIPANT)
        )

    def _require_handlers(self) -> MessageHandlers:
        if self._handlers is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "The hub's message handlers are missing.")
        return self._handlers

    def _require_sender(self) -> TurnSender:
        if self._sender is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "The hub's turn sender is missing.")
        return self._sender
