"""One erasure of Runs as a stored operation with an explicit state machine (F158 part 3; the
orchestrator, 3 Nov: a typed state, each transition written before its effect, so a resume reads
where it stopped). The operation is also the erasure's one audit record.

    fencing ──> erasing_results ──> removing_runs ──> removing_batches ──> done
       │                │
       └──> refused <───┘

`fencing`: the confirmed IDs are frozen; the Runs are being closed and checked once more. A
refusal there or in `erasing_results` (module D's own check, before it deletes) erases nothing;
the Runs this erasure closed stay closed, and the refusal names them. Every later state only
removes the frozen IDs, and a call with the same digest resumes it where it stopped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import BatchId, ProjectId, ThreadId, UserId


class ErasureState(StrEnum):
    FENCING = "fencing"
    ERASING_RESULTS = "erasing_results"
    REMOVING_RUNS = "removing_runs"
    REMOVING_BATCHES = "removing_batches"
    DONE = "done"
    REFUSED = "refused"


ERASURE_TRANSITIONS: Final[dict[ErasureState, frozenset[ErasureState]]] = {
    ErasureState.FENCING: frozenset({ErasureState.ERASING_RESULTS, ErasureState.REFUSED}),
    ErasureState.ERASING_RESULTS: frozenset({ErasureState.REMOVING_RUNS, ErasureState.REFUSED}),
    ErasureState.REMOVING_RUNS: frozenset({ErasureState.REMOVING_BATCHES}),
    ErasureState.REMOVING_BATCHES: frozenset({ErasureState.DONE}),
    ErasureState.DONE: frozenset(),
    ErasureState.REFUSED: frozenset(),
}


def require_transition(state: ErasureState, to: ErasureState) -> None:
    if to not in ERASURE_TRANSITIONS[state]:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            f"An erasure in state {state} cannot go to {to}.",
            details={"state": state.value, "to": to.value},
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ErasureOperation:
    """The confirmed list, frozen, and how far its erasure got."""

    digest: str
    """Of the inventory a person confirmed; the operation's ID."""
    project_id: ProjectId
    by: UserId
    started_at: datetime
    backup: str
    """The database backup the caller took right before."""
    state: ErasureState
    roots: tuple[ThreadId, ...]
    sub_runs: tuple[ThreadId, ...]
    batches: tuple[BatchId, ...]
    results: tuple[str, ...]
    """The Runs' knowledge results, by result key."""
    turns: tuple[str, ...]
    """The Runs' turns, whose tool uploads go with them."""
    records: dict[str, int]
    """How many records of each kind the inventory counted, by collection."""
    closed: tuple[ThreadId, ...] = ()
    """The Runs this erasure closed; reopen them after a refusal."""
    kept: dict[str, tuple[str, ...]] = field(default_factory=dict)
    """What kept the Runs, by kind, when it was refused."""

    @property
    def runs(self) -> tuple[ThreadId, ...]:
        """Sub-Runs first, then the roots: the order they are closed and removed in."""
        return (*self.sub_runs, *self.roots)
