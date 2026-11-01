"""Handling each message a connector sends (connector-protocol.md, Messages; T-11).

Every reliable message is handled idempotently by its natural key: a repeated
`turn.finished` finds its entry and is acknowledged with the same number; a repeated
`turn.accepted` finds the record running already. On `connector.hello` the server
reconciles every turn it holds for the connector: listed as running stays running; a
pending result is waited for; `dispatched` and not listed is sent again (same attempt);
`running` and neither listed nor pending failed with `turn_interrupted` and
`provider_contact: possible`, and is never repeated by itself.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ConnectorId, TurnId
from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.transport import CloseCode
from dmw.threads.connector_ownership import require_connector_owner
from dmw.threads.domain.entries import HostingReason
from dmw.threads.domain.lifecycles import ThreadState, TurnEvent, TurnState
from dmw.threads.events import ApprovedTurnStarted, TurnProgressed, publish_state_changed
from dmw.threads.protocol.connector_messages import (
    AgentSessionClosedMessage,
    AuthResponseMessage,
    CancelAcknowledgement,
    CapabilitiesChangedMessage,
    ConnectorHelloMessage,
    HeartbeatMessage,
    ReportedTurnState,
    TurnAcceptedMessage,
    TurnCancelAckMessage,
    TurnFinishedMessage,
    TurnProgressMessage,
    TurnRejectedMessage,
    TurnStatusMessage,
)
from dmw.threads.protocol.envelope import ErrorMessage
from dmw.threads.protocol.server_messages import AgentSessionCloseReason
from dmw.threads.protocol.tool_turns import ToolTurnFinished
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.dispatch import TurnSender
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.turns import TurnRecord
    from dmw.threads.ports import ConnectorIdentity, SessionTokens
    from dmw.threads.protocol.connector_messages import (
        AgentSessionClosedReason,
        ConnectorToServerMessage,
    )
    from dmw.threads.protocol.tool_approval_messages import PendingToolApproval
    from dmw.threads.protocol.values import Problem
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.turn_results import TurnResults

_logger: Final = logging.getLogger(__name__)
_OPEN_STATES: Final = (TurnState.DISPATCHED, TurnState.RUNNING, TurnState.CANCELLING)


def error_from_problem(problem: Problem) -> DmwError:
    """A connector's problem as the kernel's error, keeping its code and facts."""
    return DmwError(
        ErrorCode.of_identifier(problem.code) or ErrorCode.AGENT_FAILED,
        problem.detail,
        details=problem.details,
    )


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
    __slots__ = ("_parts",)

    def __init__(self, parts: HandlerParts) -> None:
        self._parts = parts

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
                await self._accepted(connection, TurnId.parse(message.payload.turn_id))
            case TurnRejectedMessage():
                await self._rejected(connection, message)
            case TurnStatusMessage():
                await self._status(connection, message)
            case TurnProgressMessage():
                await self._progress(connection, message)
            case TurnFinishedMessage():
                await self._finished(connection, message)
            case TurnCancelAckMessage():
                await self._cancel_acknowledged(connection, message)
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
            await self._turn_of(connection, TurnId.parse(message.payload.turn_id))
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
        await parts.storage.reports.store(
            connection.connector_id, connection.user_id, hello.report, parts.now()
        )
        await connection.send(outbound.hello_ack(parts.now(), message.message_id))
        running = {turn.turn_id for turn in hello.running_turns}
        pending = set(hello.pending_result_turn_ids)
        for turn in await parts.storage.turns.list_in_states(
            _OPEN_STATES, connector_id=connection.connector_id
        ):
            turn_text = str(turn.turn_id)
            if turn_text in running:
                if turn.state is TurnState.DISPATCHED:
                    await self.accept(turn)
                elif turn.state is TurnState.CANCELLING:
                    await parts.hub.send_cancel_again(connection, turn.turn_id)
            elif turn_text in pending:
                continue
            elif turn.state is TurnState.DISPATCHED:
                await parts.sender.send(connection, turn, first=False)
            else:
                await self._interrupted(turn)
        await parts.hub.cancel_finished(connection, running)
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
                        parts.now(), str(key), _close_reason(session.close_reason)
                    )
                )
            else:
                await parts.storage.sessions.mark_close_delivered(key)
        await self._threads_on_return(connection)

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

    # ------------------------------------------------------------ turns

    async def accept(self, turn: TurnRecord) -> TurnRecord | None:
        """A `dispatched` turn is running: on `turn.accepted`, or on a first tool call from
        its own agent session (mcp-endpoint.md, step 2). `None` if another task moved it
        first. A turn that waited for its tool's approval starts work with no entry of its own:
        it is accepted under the lock snoozes are checked and written under, so its start time
        follows every snooze written while it waited and precedes every later one (Sol r3, r4),
        and that time wakes the snoozes (F44)."""
        parts = self._parts
        if not turn.awaiting_approval:
            # A turn that waited for a free slot no longer waits (X-2).
            no_wait = {"waiting_for_slot_since": None} if turn.waiting_for_slot_since else {}
            accepted = await self._move(
                turn, TurnEvent.ACCEPTED, {"accepted_at": parts.now(), **no_wait}
            )
            if accepted is not None:
                await publish_state_changed(parts.events, parts.storage.threads, turn.thread_id)
            return accepted
        async with parts.runner.locks.held(turn.thread_id):
            started_at = parts.now()
            accepted = await self._move(
                turn,
                TurnEvent.ACCEPTED,
                {"accepted_at": started_at, "awaiting_approval": False, "pending_approval": None},
            )
        if accepted is not None:
            await publish_state_changed(parts.events, parts.storage.threads, turn.thread_id)
            await parts.events.publish(ApprovedTurnStarted(thread_id=turn.thread_id, at=started_at))
        return accepted

    async def _accepted(self, connection: ConnectorConnection, turn_id: TurnId) -> None:
        turn = await self._turn_of(connection, turn_id)
        if turn is not None and turn.state is TurnState.DISPATCHED:
            await self.accept(turn)

    async def _rejected(
        self, connection: ConnectorConnection, message: TurnRejectedMessage
    ) -> None:
        parts = self._parts
        rejection = message.payload
        turn = await self._turn_of(connection, TurnId.parse(rejection.turn_id))
        if turn is None or turn.state is not TurnState.DISPATCHED:
            return
        if turn.attempt != rejection.attempt:
            return  # a late answer to an earlier attempt
        if rejection.retriable:
            # Why it waits, one reason at a time: a tool version waiting for its owner's
            # approval, with the request the connector holds for the Thread to show (TA-6), or
            # a connector with no free slot for it now, since it first said so (X-2).
            code = error_from_problem(rejection.problem).code
            waits = code is ErrorCode.TOOL_CONSENT_REQUIRED
            pending = rejection.pending_approval if waits else None
            slot_since = (
                (turn.waiting_for_slot_since or parts.now())
                if code is ErrorCode.CONNECTOR_BUSY
                else None
            )
            moved = await self._move(
                turn,
                TurnEvent.REJECTED_RETRIABLE,
                {
                    "attempt": turn.attempt + 1,
                    "awaiting_approval": waits,
                    "pending_approval": pending.model_dump(mode="json") if pending else None,
                    "waiting_for_slot_since": slot_since,
                },
            )
            if moved is not None:
                parts.sender.hold_back(
                    turn.turn_id, parts.now() + parts.hub.policy.busy_retry_after
                )
                if (
                    waits != turn.awaiting_approval
                    or _shown(pending) != _shown(turn.pending_approval)
                    or slot_since != turn.waiting_for_slot_since
                ):
                    await publish_state_changed(parts.events, parts.storage.threads, turn.thread_id)
            return
        failed = await self._move(turn, TurnEvent.REJECTED_FINAL, {})
        if failed is None:
            return
        error = error_from_problem(rejection.problem)
        if error.code is ErrorCode.AGENT_SESSION_UNAVAILABLE and turn.session_key is not None:
            await self._forget_session(turn.session_key)
        await parts.results.fail(failed, error, provider_contact=ProviderContact.NONE)
        await parts.runner.advance(turn.thread_id)

    async def _status(self, connection: ConnectorConnection, message: TurnStatusMessage) -> None:
        turn = await self._turn_of(connection, TurnId.parse(message.payload.turn_id))
        if turn is None or turn.state.is_final:
            return
        match message.payload.state:
            case ReportedTurnState.DELIVERED | ReportedTurnState.UNKNOWN:
                if turn.finished_entry is None:
                    await self._interrupted(turn)
            case _:
                if turn.state is TurnState.DISPATCHED:
                    await self.accept(turn)

    async def _progress(
        self, connection: ConnectorConnection, message: TurnProgressMessage
    ) -> None:
        progress = message.payload
        last = connection.progress_sequences.get(progress.turn_id, 0)
        if progress.progress_sequence <= last:
            return
        connection.progress_sequences[progress.turn_id] = progress.progress_sequence
        turn = await self._parts.storage.turns.find(TurnId.parse(progress.turn_id))
        if turn is None or turn.state.is_final:
            return
        await self._parts.events.publish(
            TurnProgressed(
                thread_id=turn.thread_id,
                turn_id=turn.turn_id,
                progress_sequence=progress.progress_sequence,
                events=tuple(progress.events),
            )
        )

    async def _finished(
        self, connection: ConnectorConnection, message: TurnFinishedMessage
    ) -> None:
        parts = self._parts
        result = message.payload
        number = (
            await parts.tool_results.accept(result, connection.connector_id)
            if isinstance(result, ToolTurnFinished)
            else await parts.results.accept(result, connection.connector_id)
        )
        await connection.send(
            outbound.turn_finished_ack(parts.now(), result.turn_id, number, message.message_id)
        )
        connection.progress_sequences.pop(result.turn_id, None)
        connection.cancels_unacknowledged.pop(result.turn_id, None)
        turn = await parts.storage.turns.find(TurnId.parse(result.turn_id))
        if turn is None:
            return
        if turn.session_key is not None:
            session = await parts.storage.sessions.find(turn.session_key)
            if session is not None and session.isolated:
                await self._forget_session(turn.session_key)
            if result.problem is not None and result.problem.code == "agent_session_unavailable":
                await self._forget_session(turn.session_key)
        await parts.runner.advance(turn.thread_id)

    async def _cancel_acknowledged(
        self, connection: ConnectorConnection, message: TurnCancelAckMessage
    ) -> None:
        connection.cancels_unacknowledged.pop(message.payload.turn_id, None)
        if message.payload.state is not CancelAcknowledgement.UNKNOWN:
            return
        turn = await self._turn_of(connection, TurnId.parse(message.payload.turn_id))
        if turn is None or turn.state is not TurnState.CANCELLING or turn.accepted_at is not None:
            return
        await self._parts.results.fail(
            turn,
            DmwError(ErrorCode.TURN_INTERRUPTED, "The connector never started the turn."),
            provider_contact=ProviderContact.NONE,
            outcome=TurnOutcome.CANCELLED,
        )
        await self._parts.runner.advance(turn.thread_id)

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

    async def connector_left(self, connector_id: ConnectorId) -> None:
        await self._live_threads_changed(connector_id)

    async def _live_threads_changed(self, connector_id: ConnectorId) -> None:
        """The connector's live Threads say something new of it: its presence or its report."""
        threads = self._parts.storage.threads
        for thread in await threads.list_attached_to(connector_id, [ThreadState.LIVE]):
            await publish_state_changed(self._parts.events, threads, thread.thread_id)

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
                turn,
                DmwError(ErrorCode.CONNECTOR_REVOKED, "The host's connector was revoked."),
                provider_contact=ProviderContact.POSSIBLE,
            )
            await parts.runner.advance(turn.thread_id)

    # ------------------------------------------------------------ helpers

    async def _interrupted(self, turn: TurnRecord) -> None:
        await self._parts.results.fail(
            turn,
            DmwError(
                ErrorCode.TURN_INTERRUPTED,
                "The connector no longer runs this turn; it may have reached the provider.",
            ),
            provider_contact=ProviderContact.POSSIBLE,
        )
        await self._parts.runner.advance(turn.thread_id)

    async def _forget_session(self, key: AgentSessionKey) -> None:
        parts = self._parts
        await parts.storage.sessions.close(
            key, reason="turn_ended", now=parts.now(), delivered=True
        )
        await parts.tokens.revoke_session(key)

    async def _move(
        self, turn: TurnRecord, event: TurnEvent, changes: dict[str, object]
    ) -> TurnRecord | None:
        return await self._parts.storage.turns.transition(
            turn, event, now=self._parts.now(), changes=changes
        )

    async def _turn_of(self, connection: ConnectorConnection, turn_id: TurnId) -> TurnRecord | None:
        turn = await self._parts.storage.turns.find(turn_id)
        require_connector_owner(
            turn.connector_id if turn is not None else None, connection.connector_id
        )
        return turn


def _shown(pending: PendingToolApproval | None) -> object:
    """What the Thread shows of a waiting request: each attempt renews only its expiry."""
    return None if pending is None else pending.model_dump(exclude={"expires_at"})


def _close_reason(stored: str | None) -> AgentSessionCloseReason:
    try:
        return AgentSessionCloseReason(stored or AgentSessionCloseReason.RESET.value)
    except ValueError:
        return AgentSessionCloseReason.RESET
