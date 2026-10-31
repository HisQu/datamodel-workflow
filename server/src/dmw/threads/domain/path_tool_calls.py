"""The tool runs agents asked for on a path (`run_tool`, W2-6), folded once: the open ones,
which run inside their agent turn and move no step, and every one with how it ended (WD-4
L-2a, L2-C2). A call belongs to the attempt of its agent's step through the request that
started its agent turn, never by step key or entry range, so a rerun's attempt and a new
Workflow's show their own calls only. Pure."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from dmw.threads.domain.path_types import CalledRun, ToolCall

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import OpenTurn
    from dmw.threads.domain.tool_turn_entries import (
        ToolTurnFinishedPayload,
        ToolTurnRequestedPayload,
    )


@dataclass(slots=True)
class PathToolCalls:
    open: dict[str, CalledRun] = field(default_factory=dict)
    """Turn ID → each call not finished yet."""
    history: dict[str, ToolCall] = field(default_factory=dict)
    """Turn ID → every call of this path, in the order asked."""

    def requested(
        self, number: int, payload: ToolTurnRequestedPayload, asking: OpenTurn | None
    ) -> None:
        """An agent turn asked for a run (`payload.called_in`): `asking` is the open turn, the
        caller when its ID matches; a reply's call has no step."""
        caller = asking if asking is not None and asking.turn_id == payload.called_in else None
        self.open[payload.turn_id] = CalledRun(
            request_entry=number, step_key=caller.step_key if caller is not None else None
        )
        self.history[payload.turn_id] = ToolCall(
            turn_id=payload.turn_id,
            request_entry=number,
            agent_request=caller.request_entry if caller is not None else None,
            tool=payload.run.tool,
            tool_name=payload.run.tool_name,
        )

    def finished(self, number: int, payload: ToolTurnFinishedPayload) -> bool:
        """`True` when the run was an agent's call, which leaves its agent turn open."""
        if self.open.pop(payload.turn_id, None) is None:
            return False
        call = self.history[payload.turn_id]
        self.history[payload.turn_id] = replace(
            call, finished_entry=number, outcome=payload.outcome
        )
        return True

    def forked(self) -> None:
        """A branch: the parent's open calls finish on the parent's path, never on this one, so
        they stay its history marked left open, never active (Sol code review c1, C1-02)."""
        for turn_id in self.open:
            self.history[turn_id] = replace(self.history[turn_id], left_open=True)
        self.open.clear()
