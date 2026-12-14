"""Handling the messages a connector sends about one turn (connector-protocol.md, Messages;
T-11).

Each message becomes a command the turn's record decides (`turn_control`), with the
connector, attempt and answered frame as its evidence; nothing here writes the record. Every
reliable message is handled idempotently: a repeated `turn.finished` finds its entry and is
acknowledged with the same number; a repeated `turn.accepted` finds the record running; an
answer to an older `turn.start` moves nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_ownership import require_connector_owner
from dmw.threads.domain.thread_status import WaitKind
from dmw.threads.domain.turn_control import (
    Accept,
    FinalRejection,
    Requeue,
    ServerEnd,
    StartReply,
    Verdict,
)
from dmw.threads.events import ApprovedTurnStarted, TurnProgressed, publish_state_changed
from dmw.threads.protocol.connector_messages import (
    CancelAcknowledgement,
    ReportedTurnState,
)
from dmw.threads.protocol.server_messages import AgentSessionCloseReason
from dmw.threads.protocol.tool_runs import ToolRunFinished
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from dmw.kernel.ids import AgentSessionKey, ConnectorId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.handlers import HandlerParts
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.protocol.connector_messages import (
        TurnCancelAckMessage,
        TurnFinishedMessage,
        TurnProgressMessage,
        TurnRejectedMessage,
        TurnStatusMessage,
    )
    from dmw.threads.protocol.tool_approval_messages import PendingToolApproval
    from dmw.threads.protocol.values import Problem


def error_from_problem(problem: Problem) -> DmwError:
    """A connector's problem as the kernel's error, keeping its code and facts."""
    return DmwError(
        ErrorCode.of_identifier(problem.code) or ErrorCode.AGENT_FAILED,
        problem.detail,
        details=problem.details,
    )


@final
class TurnMessages:
    __slots__ = ("_parts",)

    def __init__(self, parts: HandlerParts) -> None:
        self._parts = parts

    async def accept(
        self, turn: TurnRecord, connector_id: ConnectorId | None, attempt: int | None = None
    ) -> TurnRecord | None:
        """The connector started the turn: on `turn.accepted`, `turn.status` running, or a
        first tool call from its own agent session (mcp-endpoint.md, step 2; no connector).
        The running record, or `None` if the record did not move it; one whose result was
        decided or that is being cancelled gets `turn.cancel` instead. A turn that waited for
        its tool's approval starts work with no entry of its own: it is accepted under the
        lock snoozes are checked and written under, so its start time follows every snooze
        written while it waited and precedes every later one (Sol r3, r4), and that time
        wakes the snoozes (F44)."""
        parts = self._parts
        command = Accept(connector_id, attempt)
        if not turn.awaiting_approval:
            decision = await parts.storage.turns.apply(turn.turn_id, command, now=parts.now())
        else:
            async with parts.runner.locks.held(turn.thread_id):
                decision = await parts.storage.turns.apply(turn.turn_id, command, now=parts.now())
        if decision.cancel_at is not None:
            await parts.hub.send_cancel(decision.cancel_at, turn.turn_id)
        if decision.verdict is not Verdict.APPLIED:
            return None
        await publish_state_changed(parts.events, parts.storage.threads, turn.thread_id)
        started_at = decision.record.accepted_at
        if turn.awaiting_approval and started_at is not None:
            await parts.events.publish(ApprovedTurnStarted(thread_id=turn.thread_id, at=started_at))
        return decision.record

    async def accepted(
        self, connection: ConnectorConnection, turn_id: TurnId, attempt: int
    ) -> None:
        turn = await self.turn_of(connection, turn_id)
        if turn is not None:
            await self.accept(turn, connection.connector_id, attempt)

    async def rejected(self, connection: ConnectorConnection, message: TurnRejectedMessage) -> None:
        parts = self._parts
        rejection = message.payload
        turn = await self.turn_of(connection, TurnId.parse(rejection.turn_id))
        if turn is None:
            return
        reply = StartReply(connection.connector_id, rejection.attempt, message.in_reply_to)
        error = error_from_problem(rejection.problem)
        if rejection.retriable:
            # Why it waits, one reason at a time: a tool version waiting for its owner's
            # approval, with the request the connector holds for the Thread to show (TA-6), or
            # a connector with no free slot for it now, since it first said so (X-2).
            wait = _WAITS.get(error.code)
            pending = rejection.pending_approval if wait is WaitKind.APPROVAL else None
            requeue = Requeue(reply, wait, pending)
            decision = await parts.storage.turns.apply(turn.turn_id, requeue, now=parts.now())
            if decision.verdict is not Verdict.APPLIED:
                return
            parts.sender.hold_back(turn.turn_id, parts.now() + parts.hub.policy.busy_retry_after)
            requeued = decision.record
            if (
                requeued.awaiting_approval != turn.awaiting_approval
                or _shown(requeued.pending_approval) != _shown(turn.pending_approval)
                or requeued.waiting_for_slot_since != turn.waiting_for_slot_since
            ):
                await publish_state_changed(parts.events, parts.storage.threads, turn.thread_id)
            return
        unsent = await parts.results.server_completion(turn, error, TurnOutcome.FAILED)
        if await parts.results.keep(turn, unsent, FinalRejection(reply)) is None:
            return
        if error.code is ErrorCode.AGENT_SESSION_UNAVAILABLE:
            await self._close_sessions_on(turn, connection.connector_id)
        await parts.runner.advance(turn.thread_id)

    async def status(self, connection: ConnectorConnection, message: TurnStatusMessage) -> None:
        turn = await self.turn_of(connection, TurnId.parse(message.payload.turn_id))
        if turn is None or turn.state.is_final:
            return
        match message.payload.state:
            case ReportedTurnState.DELIVERED | ReportedTurnState.UNKNOWN:
                await self.interrupted(turn)
            case _:
                await self.accept(turn, connection.connector_id)

    async def progress(self, connection: ConnectorConnection, message: TurnProgressMessage) -> None:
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

    async def finished(self, connection: ConnectorConnection, message: TurnFinishedMessage) -> None:
        parts = self._parts
        result = message.payload
        if isinstance(result, ToolRunFinished):
            number = await parts.tool_results.accept_run(result, connection.connector_id)
        else:
            number = await parts.results.accept(result, connection.connector_id)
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
                await self._close_sessions_on(turn, connection.connector_id)
        await parts.runner.advance(turn.thread_id)

    async def cancel_acknowledged(
        self, connection: ConnectorConnection, message: TurnCancelAckMessage
    ) -> None:
        """An answer to this connection's newest `turn.cancel` for the turn; any other moves
        nothing. `unknown` then proves the connector never started the turn: the lane sent
        its `turn.start` first, on this socket, and the connector did not know it."""
        sent = connection.cancels_unacknowledged.get(message.payload.turn_id)
        if sent is None or sent.message_id != message.in_reply_to:
            return
        del connection.cancels_unacknowledged[message.payload.turn_id]
        if message.payload.state is not CancelAcknowledgement.UNKNOWN:
            return
        turn = await self.turn_of(connection, TurnId.parse(message.payload.turn_id))
        if turn is None:
            return
        never = DmwError(ErrorCode.TURN_INTERRUPTED, "The connector never started the turn.")
        end = ServerEnd(never_started=True)
        results = self._parts.results
        if await results.fail(turn, never, outcome=TurnOutcome.CANCELLED, end=end) is not None:
            await self._parts.runner.advance(turn.thread_id)

    async def interrupted(self, turn: TurnRecord, *, sent_only: bool = False) -> None:
        """The connector no longer runs the turn: `turn_interrupted`, and its provider may
        have been reached."""
        lost = DmwError(
            ErrorCode.TURN_INTERRUPTED,
            "The connector no longer runs this turn; it may have reached the provider.",
        )
        end = ServerEnd(sent_only=sent_only)
        if await self._parts.results.fail(turn, lost, end=end) is not None:
            await self._parts.runner.advance(turn.thread_id)

    async def turn_of(self, connection: ConnectorConnection, turn_id: TurnId) -> TurnRecord | None:
        turn = await self._parts.storage.turns.find(turn_id)
        require_connector_owner(
            turn.connector_id if turn is not None else None, connection.connector_id
        )
        return turn

    async def _close_sessions_on(self, turn: TurnRecord, connector_id: ConnectorId) -> None:
        """The PC opened or continued no session for the turn: close the Thread's sessions
        there, on the PC too, so the one it may still hold (a continued one it refused, or
        the Thread's own beside an isolated one) does not refuse the fresh turn the runner
        asks once more (T-5; the connector keeps one live session per Thread and agent)."""
        await self._parts.hub.close_thread_sessions(
            turn.thread_id, AgentSessionCloseReason.RESET, on=connector_id
        )

    async def _forget_session(self, key: AgentSessionKey) -> None:
        parts = self._parts
        await parts.storage.sessions.close(
            key, reason="turn_ended", now=parts.now(), delivered=True
        )
        await parts.tokens.revoke_session(key)


_WAITS = {
    ErrorCode.TOOL_CONSENT_REQUIRED: WaitKind.APPROVAL,
    ErrorCode.CONNECTOR_BUSY: WaitKind.SLOT,
}
"""What a retriable rejection's turn waits for, by its code; others wait for nothing."""


def _shown(pending: PendingToolApproval | None) -> object:
    """What the Thread shows of a waiting request: each attempt renews only its expiry."""
    return None if pending is None else pending.model_dump(exclude={"expires_at"})
