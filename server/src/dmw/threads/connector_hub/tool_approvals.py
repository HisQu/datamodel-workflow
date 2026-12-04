"""Answering a waiting tool version from the Thread (connector.md TA-6, 29 Oct; built
provisionally, awaiting acceptance).

The host answers in the web app wherever they are signed in; the hub relays the answer to the
connector that holds the request and returns what the connector made of it, like the other
requests a person makes of their own PC (`pc_requests`). The server records no answer: the
connector owns whether the request still waits, and the turn's next attempt runs or fails by
the answer the connector recorded.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.connector_hub import outbound
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.protocol.tool_approval_messages import (
    TOOL_APPROVALS_FEATURE,
    ToolApprovalAnswer,
    ToolApprovalOutcome,
)
from dmw.threads.services.thread_log.guards import require_host

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.ids import ThreadId, TurnId, UserId
    from dmw.threads.connector_hub.dispatch import TurnSender
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.connector_hub.pc_requests import PcRequestUnanswered
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.protocol.tool_approval_messages import ToolApprovalChoice
    from dmw.threads.services.turns.runner import Runner


_WAITING_STATES: Final = frozenset({TurnState.QUEUED, TurnState.DISPATCHED})
"""A turn that waits for approval is queued, or sent again for its next attempt."""


@final
class ToolApprovals:
    __slots__ = ("_hub", "_now", "_runner", "_sender", "_storage")

    def __init__(
        self,
        *,
        hub: ConnectorHub,
        sender: TurnSender,
        storage: ThreadsStorage,
        runner: Runner,
        now: Callable[[], datetime],
    ) -> None:
        self._hub = hub
        self._sender = sender
        self._storage = storage
        self._runner = runner
        self._now = now

    async def answer(
        self,
        thread_id: ThreadId,
        turn_id: TurnId,
        *,
        request_id: str,
        choice: ToolApprovalChoice,
        actor: UserId,
    ) -> ToolApprovalOutcome | PcRequestUnanswered:
        """Relay the host's answer to the request `turn_id` waits on. Only the Thread's host,
        who hosted the turn, may answer. `not_pending` when the turn no longer waits on that
        request, so the person sees the answer someone gave first."""
        loaded = await self._runner.load(thread_id)
        require_host(loaded.view, actor)
        turn = await self._storage.turns.find(turn_id)
        if turn is None or turn.thread_id != thread_id:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This Thread has no turn with this ID.",
                details={"resource_kind": "turn", "turn_id": str(turn_id)},
            )
        if turn.host != actor:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "Only the person whose PC ran this turn may answer for it.",
                details={"resource_kind": "turn", "rule": "turn_host_only"},
            )
        pending = turn.pending_approval
        if (
            turn.state not in _WAITING_STATES
            or turn.connector_id is None
            or pending is None
            or pending.request_id != request_id
        ):
            return ToolApprovalOutcome.NOT_PENDING
        return await self._relay(
            turn,
            ToolApprovalAnswer(
                request_id=pending.request_id,
                turn_id=str(turn.turn_id),
                tool_ref=pending.tool.tool_ref,
                input_digest=pending.input_digest,
                answer=choice,
                answered_by=str(actor),
            ),
        )

    async def _relay(
        self, turn: TurnRecord, answer: ToolApprovalAnswer
    ) -> ToolApprovalOutcome | PcRequestUnanswered:
        """Send the answer to the connector the turn was sent to and wait for what it made of
        it. Once it recorded the answer, the turn is sent again at once instead of after the
        retry pause. Raises `connector_offline` when that connector is not connected."""
        connection = self._hub.connection(turn.connector_id) if turn.connector_id else None
        if connection is None:
            raise DmwError(ErrorCode.CONNECTOR_OFFLINE, "The connector is not connected now.")
        frame, message_id = outbound.tool_approval_answer(self._now(), answer)
        outcome = await connection.tool_approval_answers.ask(
            connection, feature=TOOL_APPROVALS_FEATURE, frame=frame, message_id=message_id
        )
        if outcome is ToolApprovalOutcome.RECORDED:
            self._sender.hold_back(turn.turn_id, self._now())
            await self._hub.dispatch_thread(turn.thread_id)
        return outcome
