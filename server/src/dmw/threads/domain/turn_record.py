"""A turn's record as module C reads it (threads.md T-4, T-11, Turn): where delivery stands.

The log says what was requested and what came back; the record says where delivery stands.
Only `TurnRepository.apply` writes it, by the rules of `turn_control.decide`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.domain.thread_status import TurnWait, WaitKind
from dmw.threads.domain.tool_turn_entries import ToolRunOutcome
from dmw.threads.domain.turn_entries import TurnFinishedPayload

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.fencing import FencingToken
    from dmw.kernel.ids import AgentSessionKey, ConnectorId, ProjectId, ThreadId, TurnId, UserId
    from dmw.threads.domain.lifecycles import TurnState
    from dmw.threads.protocol.tool_approval_messages import PendingToolApproval
    from dmw.threads.protocol.turns import AgentSessionMode
    from dmw.threads.screening import SecretScreening

type TurnCompletion = TurnFinishedPayload | ToolRunOutcome
"""A turn's result, kept on its record before any entry is written from it: an agent turn's
`turn_finished` payload, or a tool turn's run (ADR-0026, option A). The connector's, a
built-in tool's or the server's, which ends a turn itself."""


def screened_completion(completion: TurnCompletion, screening: SecretScreening) -> TurnCompletion:
    """`completion` with its problem as a Run may show it (D-4). A server before 3 Dec kept a
    rejection's problem unscreened; it is screened as it enters the log."""
    if completion.problem is None:
        return completion
    return completion.model_copy(update={"problem": completion.problem.screened(screening)})


@dataclass(frozen=True, slots=True, kw_only=True)
class TurnRecord:
    turn_id: TurnId
    thread_id: ThreadId
    project_id: ProjectId
    request_entry: int
    host: UserId
    """The host when the turn was requested; the agent acts with their rights (Q-42)."""
    state: TurnState
    attempt: int
    connector_id: ConnectorId | None
    """The connector it was last sent to; never cleared."""
    session_key: AgentSessionKey | None
    """`None` for a tool turn."""
    session_mode: AgentSessionMode | None
    runs_on_server: bool
    """A built-in tool turn: never sent to a connector (processes.md P-3)."""
    created_at: datetime
    dispatched_at: datetime | None
    accepted_at: datetime | None
    finished_entry: int | None
    cancel_reason: str | None
    updated_at: datetime
    lease_token: FencingToken | None
    """A built-in turn's fencing token, from its newest claim; with `lease_expires_at`."""
    lease_expires_at: datetime | None
    """When a built-in turn's claim runs out unless its holder renews it."""
    revision: int | None = None
    """Grows with each write; `None` for a record stored before turn record shape 2."""
    completion: TurnCompletion | None = None
    """The turn's result once one is decided, until its entry is recorded."""
    last_start: str | None = None
    """The message ID of the newest `turn.start` the record granted; an answer to an older
    one moves nothing."""
    awaiting_approval: bool = False
    """The host's connector waits for its owner to approve the tool version (TR-B1-01): the
    turn is queued and sent again, not failed; cleared once it is accepted."""
    pending_approval: PendingToolApproval | None = None
    """While `awaiting_approval`: the request as the connector last reported it, for the
    Thread to show (connector.md TA-6)."""
    waiting_for_slot_since: datetime | None = None
    """The host's connector had no free slot for it (`connector_busy`) when it was offered,
    from then on (X-2). Cleared once it is accepted, or once it waits for its tool's approval
    instead; a turn waits for one of the two at a time."""

    @property
    def is_open(self) -> bool:
        """Nothing decided its result yet: it may still be started, or end."""
        return not self.state.is_final and self.completion is None and self.finished_entry is None

    @property
    def wait(self) -> TurnWait | None:
        """What it waits for, if it is open and waits (TR-B1-01, X-2): one at a time."""
        if self.state.is_final:
            return None
        if self.awaiting_approval:
            return TurnWait(
                kind=WaitKind.APPROVAL,
                turn_id=str(self.turn_id),
                request_entry=self.request_entry,
                since=None,
                approval=self.pending_approval,
            )
        if self.waiting_for_slot_since is not None:
            return TurnWait(
                kind=WaitKind.SLOT,
                turn_id=str(self.turn_id),
                request_entry=self.request_entry,
                since=self.waiting_for_slot_since,
                approval=None,
            )
        return None
