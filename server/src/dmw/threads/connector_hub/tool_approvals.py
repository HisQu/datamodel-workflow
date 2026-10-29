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

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.protocol.tool_approval_messages import (
    ToolApprovalAnswer,
    ToolApprovalOutcome,
)
from dmw.threads.services.thread_log.guards import require_host

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId, TurnId, UserId
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.connector_hub.pc_requests import PcRequestUnanswered
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.protocol.tool_approval_messages import ToolApprovalChoice
    from dmw.threads.services.turns.runner import Runner


_WAITING_STATES: Final = frozenset({TurnState.QUEUED, TurnState.DISPATCHED})
"""A turn that waits for approval is queued, or sent again for its next attempt."""


@final
class ToolApprovals:
    __slots__ = ("_hub", "_runner", "_storage")

    def __init__(self, *, hub: ConnectorHub, storage: ThreadsStorage, runner: Runner) -> None:
        self._hub = hub
        self._storage = storage
        self._runner = runner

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
        return await self._hub.answer_tool_approval(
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
