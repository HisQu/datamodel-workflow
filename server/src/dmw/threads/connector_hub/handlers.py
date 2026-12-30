"""Handling each message a connector sends (connector-protocol.md, Messages; T-11).

The messages about one turn are handled in `turn_messages.py`. On `connector.hello` the
server reconciles every turn it holds for the connector: each listed as running counts as
accepted, so a `dispatched` one runs and one whose result was decided, or that is being
cancelled, gets `turn.cancel`; a pending result is waited for; `dispatched` and not listed
is offered again (same attempt); `running` and neither listed nor pending failed with
`turn_interrupted` and `provider_contact: possible`, and is never repeated by itself.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.background_tasks import ended_or_logged
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ConnectorId, TurnId
from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.transport import CloseCode
from dmw.threads.connector_hub.turn_messages import TurnMessages
from dmw.threads.connector_ownership import require_connector_owner
from dmw.threads.domain.entries import HostingReason
from dmw.threads.domain.lifecycles import ThreadState, TurnState
from dmw.threads.events import publish_state_changed
from dmw.threads.protocol.connector_messages import (
    AgentSessionClosedMessage,
    AuthResponseMessage,
    CapabilitiesChangedMessage,
    ConnectorHello,
    ConnectorHelloMessage,
    HeartbeatMessage,
    TurnAcceptedMessage,
    TurnCancelAckMessage,
    TurnFinishedMessage,
    TurnProgressMessage,
    TurnRejectedMessage,
    TurnStatusMessage,
)
from dmw.threads.protocol.envelope import ErrorMessage

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.dispatch import TurnSender
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ConnectorIdentity, SessionTokens
    from dmw.threads.protocol.connector_messages import (
        AgentSessionClosedReason,
        ConnectorToServerMessage,
    )
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.turn_results import TurnResults

_logger: Final = logging.getLogger(__name__)
_OPEN_STATES: Final = (TurnState.DISPATCHED, TurnState.RUNNING, TurnState.CANCELLING)


@dataclass(frozen=True, slots=True, kw_only=True)
class HandlerParts:
    hub: ConnectorHub
    sender: TurnSender
    storage: ThreadsStorage
    results: TurnResults
    tool_results: ToolTurnResults
    runner: Runner
    hosting: Hosting
    identity: ConnectorIdentity
    tokens: SessionTokens
    events: EventBus
    now: Callable[[], datetime]


@final
class MessageHandlers:
    __slots__ = ("_parts", "_turns")

    def __init__(self, parts: HandlerParts) -> None:
        self._parts = parts
        self._turns = TurnMessages(parts)

    async def handle(
        self, connection: ConnectorConnection, message: ConnectorToServerMessage
    ) -> None:
        await self._check_ownership(connection, message)
        match message:
            case ConnectorHelloMessage():
                await self._hello(connection, message)
            case CapabilitiesChangedMessage():
                await self._parts.storage.reports.store(
                    connection.connector_id,
                    connection.user_id,
                    message.payload.report,
                    self._parts.now(),
                )
                await connection.send(
                    outbound.capabilities_ack(self._parts.now(), message.message_id)
                )
                # Its live Threads' facts say whether their route runs now.
                await self._live_threads_changed(connection.connector_id)
            case TurnAcceptedMessage():
                accepted = message.payload
                await self._turns.accepted(
                    connection, TurnId.parse(accepted.turn_id), accepted.attempt
                )
            case TurnRejectedMessage():
                await self._turns.rejected(connection, message)
            case TurnStatusMessage():
                await self._turns.status(connection, message)
            case TurnProgressMessage():
                await self._turns.progress(connection, message)
            case TurnFinishedMessage():
                await self._turns.finished(connection, message)
            case TurnCancelAckMessage():
                await self._turns.cancel_acknowledged(connection, message)
            case AgentSessionClosedMessage():
                await self._session_closed(
                    AgentSessionKey.parse(message.payload.session_key), message.payload.reason
                )
            case HeartbeatMessage():
                await self._heartbeat(connection, message)
            case ErrorMessage():
                _logger.info(
                    "A connector reported a problem",
                    extra=log_fields(
                        connector_id=str(connection.connector_id),
                        error_code=message.payload.problem.code,
                    ),
                )
            case AuthResponseMessage():
                raise DmwError(
                    ErrorCode.MESSAGE_TYPE_UNSUPPORTED,
                    "The connection is authenticated already.",
                    details={"message_type": message.type},
                )

    async def accept(self, turn: TurnRecord) -> TurnRecord | None:
        """A first tool call from the turn's own agent session accepts it
        (`TurnMessages.accept`)."""
        return await self._turns.accept(turn, None)

    async def _check_ownership(
        self, connection: ConnectorConnection, message: ConnectorToServerMessage
    ) -> None:
        # Validate all resource-bearing messages before acknowledgements or mutations.
        if isinstance(
            message,
            (
                TurnAcceptedMessage,
                TurnRejectedMessage,
                TurnStatusMessage,
                TurnProgressMessage,
                TurnFinishedMessage,
                TurnCancelAckMessage,
            ),
        ):
            await self._turns.turn_of(connection, TurnId.parse(message.payload.turn_id))
        elif isinstance(message, AgentSessionClosedMessage):
            session = await self._parts.storage.sessions.find(
                AgentSessionKey.parse(message.payload.session_key)
            )
            require_connector_owner(
                ConnectorId(session.connector_id) if session is not None else None,
                connection.connector_id,
            )

    # ------------------------------------------------------------ hello and reconciliation

    async def _hello(self, connection: ConnectorConnection, message: ConnectorHelloMessage) -> None:
        parts = self._parts
        hello = message.payload
        running = (turn.turn_id for turn in hello.running_turns)
        held = connection.held_turns = frozenset((*running, *hello.pending_result_turn_ids))
        # Before the ack, so a connector whose hello fails pauses longer each time it returns.
        taking, connector = self._take(connection, hello), str(connection.connector_id)
        if not await ended_or_logged(taking, _logger, "Taking a hello", connector_id=connector):
            await connection.close(CloseCode.SERVER_ERROR)
            return
        await connection.send(outbound.hello_ack(parts.now(), message.message_id))
        for turn in await parts.storage.turns.list_in_states(
            _OPEN_STATES, connector_id=connection.connector_id
        ):
            if str(turn.turn_id) in held:
                continue
            if turn.state is TurnState.DISPATCHED:
                parts.sender.hold_back(turn.turn_id, parts.now())  # a reconnect waits for no pause
                await parts.sender.offer(connection, turn)
            else:
                await self._turns.interrupted(turn, sent_only=True)
        live_sessions = set(hello.live_agent_sessions)
        for session in await parts.storage.sessions.active_of_connector(connection.connector_id):
            key = AgentSessionKey(session.session_key)
            if str(key) not in live_sessions:
                await parts.storage.sessions.close(
                    key, reason="connector_restarted", now=parts.now(), delivered=True
                )
                await parts.tokens.revoke_session(key)
        for session in await parts.storage.sessions.undelivered_closes(connection.connector_id):
            key = AgentSessionKey(session.session_key)
            if str(key) in live_sessions:
                await connection.send(
                    outbound.session_close(
                        parts.now(), str(key), outbound.close_reason_of(session.close_reason)
                    )
                )
            else:
                await parts.storage.sessions.mark_close_delivered(key)
        await self._threads_on_return(connection)

    async def _take(self, connection: ConnectorConnection, hello: ConnectorHello) -> None:
        """What a hello's ack stands for: the turns it runs are accepted, its report is stored."""
        # One rule with `turn.accepted`: a turn whose result was recorded, such as one refused
        # after its send (SOT-01b), or one being cancelled, gets `turn.cancel`.
        running = [TurnId.parse(turn.turn_id) for turn in hello.running_turns]
        for turn in await self._parts.storage.turns.find_many(running):
            await self._turns.accept(turn, connection.connector_id)
        await self._parts.storage.reports.store(
            connection.connector_id, connection.user_id, hello.report, self._parts.now()
        )

    async def _threads_on_return(self, connection: ConnectorConnection) -> None:
        parts = self._parts
        if parts.hub.policy.reattach_on_reconnect:
            for thread in await parts.storage.threads.list_attached_to(
                connection.connector_id, [ThreadState.SAVED]
            ):
                await parts.hosting.live_again(thread.thread_id, connection.connector_id)
        for thread in await parts.storage.threads.list_attached_to(
            connection.connector_id, [ThreadState.LIVE]
        ):
            await publish_state_changed(parts.events, parts.storage.threads, thread.thread_id)
            await parts.sender.dispatch_thread(thread.thread_id)

    # ------------------------------------------------------------ sessions and heartbeats

    async def _session_closed(self, key: AgentSessionKey, reason: AgentSessionClosedReason) -> None:
        """The connector no longer has the session; its Thread's next turn is `fresh` (T-5).
        `evicted`: it gave its agent process slot to another Thread's session (CN-14)."""
        parts = self._parts
        _logger.info(
            "A connector closed an agent session",
            extra=log_fields(session_key=str(key), reason=reason.value),
        )
        if not await parts.storage.sessions.close(
            key, reason="closed_by_connector", now=parts.now(), delivered=True
        ):
            await parts.storage.sessions.mark_close_delivered(key)
        await parts.tokens.revoke_session(key)

    async def _heartbeat(self, connection: ConnectorConnection, message: HeartbeatMessage) -> None:
        parts = self._parts
        await connection.send(outbound.heartbeat_ack(parts.now(), message.message_id))
        if not await parts.identity.is_active(connection.connector_id):
            await parts.tokens.revoke_connector(connection.connector_id)
            await connection.close(CloseCode.AUTHENTICATION)

    # ------------------------------------------------------------ connector-wide

    async def connector_left(self, connector_id: ConnectorId, *, told: Callable[[], None]) -> None:
        """Tell the followers of each live Thread it hosts; `told` after each one."""
        await self._live_threads_changed(connector_id, told)

    async def _live_threads_changed(
        self, connector_id: ConnectorId, told: Callable[[], None] = lambda: None
    ) -> None:
        """The connector's live Threads say something new of it: its presence or its report."""
        threads = self._parts.storage.threads
        for thread in await threads.list_attached_to(connector_id, [ThreadState.LIVE]):
            await publish_state_changed(self._parts.events, threads, thread.thread_id)
            told()

    async def connector_revoked(self, connector_id: ConnectorId) -> None:
        """Save its Threads, close its sessions, fail what it was running (T-8)."""
        parts = self._parts
        for thread in await parts.storage.threads.list_attached_to(
            connector_id, [ThreadState.LIVE, ThreadState.SAVED]
        ):
            await parts.hosting.save_after_offline(
                thread.thread_id, HostingReason.CONNECTOR_REVOKED, connector_id=connector_id
            )
        for session in await parts.storage.sessions.active_of_connector(connector_id):
            await parts.storage.sessions.close(
                AgentSessionKey(session.session_key),
                reason="connector_revoked",
                now=parts.now(),
                delivered=True,
            )
        for turn in await parts.storage.turns.list_in_states(
            (TurnState.QUEUED, *_OPEN_STATES), connector_id=connector_id
        ):
            await parts.results.fail(
                turn, DmwError(ErrorCode.CONNECTOR_REVOKED, "The host's connector was revoked.")
            )
            await parts.runner.advance(turn.thread_id)
