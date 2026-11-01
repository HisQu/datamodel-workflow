"""Handling the messages a connector sends about one turn (connector-protocol.md, Messages;
T-11).

Every reliable message is handled idempotently by its natural key: a repeated
`turn.finished` finds its entry and is acknowledged with the same number; a repeated
`turn.accepted` finds the record running already.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_ownership import require_connector_owner
from dmw.threads.domain.lifecycles import TurnEvent, TurnState
from dmw.threads.events import ApprovedTurnStarted, TurnProgressed, publish_state_changed
from dmw.threads.protocol.connector_messages import (
    CancelAcknowledgement,
    ReportedTurnState,
)
from dmw.threads.protocol.tool_turns import ToolTurnFinished
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome

if TYPE_CHECKING:
    from dmw.kernel.ids import AgentSessionKey
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.handlers import HandlerParts
    from dmw.threads.persistence.turns import TurnRecord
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

    async def accepted(self, connection: ConnectorConnection, turn_id: TurnId) -> None:
        turn = await self.turn_of(connection, turn_id)
        if turn is not None and turn.state is TurnState.DISPATCHED:
            await self.accept(turn)

    async def rejected(self, connection: ConnectorConnection, message: TurnRejectedMessage) -> None:
        parts = self._parts
        rejection = message.payload
        turn = await self.turn_of(connection, TurnId.parse(rejection.turn_id))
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

    async def status(self, connection: ConnectorConnection, message: TurnStatusMessage) -> None:
        turn = await self.turn_of(connection, TurnId.parse(message.payload.turn_id))
        if turn is None or turn.state.is_final:
            return
        match message.payload.state:
            case ReportedTurnState.DELIVERED | ReportedTurnState.UNKNOWN:
                if turn.finished_entry is None:
                    await self.interrupted(turn)
            case _:
                if turn.state is TurnState.DISPATCHED:
                    await self.accept(turn)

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

    async def cancel_acknowledged(
        self, connection: ConnectorConnection, message: TurnCancelAckMessage
    ) -> None:
        connection.cancels_unacknowledged.pop(message.payload.turn_id, None)
        if message.payload.state is not CancelAcknowledgement.UNKNOWN:
            return
        turn = await self.turn_of(connection, TurnId.parse(message.payload.turn_id))
        if turn is None or turn.state is not TurnState.CANCELLING or turn.accepted_at is not None:
            return
        await self._parts.results.fail(
            turn,
            DmwError(ErrorCode.TURN_INTERRUPTED, "The connector never started the turn."),
            provider_contact=ProviderContact.NONE,
            outcome=TurnOutcome.CANCELLED,
        )
        await self._parts.runner.advance(turn.thread_id)

    async def interrupted(self, turn: TurnRecord) -> None:
        await self._parts.results.fail(
            turn,
            DmwError(
                ErrorCode.TURN_INTERRUPTED,
                "The connector no longer runs this turn; it may have reached the provider.",
            ),
            provider_contact=ProviderContact.POSSIBLE,
        )
        await self._parts.runner.advance(turn.thread_id)

    async def turn_of(self, connection: ConnectorConnection, turn_id: TurnId) -> TurnRecord | None:
        turn = await self._parts.storage.turns.find(turn_id)
        require_connector_owner(
            turn.connector_id if turn is not None else None, connection.connector_id
        )
        return turn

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


def _shown(pending: PendingToolApproval | None) -> object:
    """What the Thread shows of a waiting request: each attempt renews only its expiry."""
    return None if pending is None else pending.model_dump(exclude={"expires_at"})
