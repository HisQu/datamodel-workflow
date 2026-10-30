"""The open turn of a Thread as its overview shows it (threads.md T-5)."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict

from dmw.threads import ThreadOverview, TurnExecutor, TurnKind, TurnState


class OpenTurnBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    turn_id: str
    state: TurnState | None
    turn_kind: TurnKind
    executor: TurnExecutor
    """Who runs it: the agent, or a tool (no agent works on a tool step)."""
    step_key: str | None
    request_entry: int
    requested_at: datetime
    awaiting_approval: bool = False
    """It waits for the host PC's owner to approve its tool version (TR-B1-01); it runs once
    approved, without a retry."""
    waiting_for_slot_since: datetime | None = None
    """The host's connector has had no free slot for it since then (X-2); it starts by
    itself once one is free."""

    @classmethod
    def of(cls, overview: ThreadOverview) -> Self | None:
        """The overview's open turn, with its record's state; `None` without one."""
        open_turn, record = overview.loaded.view.open_turn, overview.open_turn
        if open_turn is None:
            return None
        return cls(
            turn_id=open_turn.turn_id,
            state=record.state if record is not None else None,
            turn_kind=open_turn.turn_kind,
            executor=open_turn.executor,
            step_key=open_turn.step_key,
            request_entry=open_turn.request_entry,
            requested_at=open_turn.requested_at,
            awaiting_approval=record is not None and record.awaiting_approval,
            waiting_for_slot_since=record.waiting_for_slot_since if record is not None else None,
        )
