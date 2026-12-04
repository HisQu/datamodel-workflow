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

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import BatchId, ProjectId, ThreadId, UserId


class ErasureKeptKind(StrEnum):
    """What keeps Runs from their erasure: the dry run's, a refusal's and the record's one
    vocabulary, which the screen names (Johannes, 3 Nov 23:45: a Run is removed in the app)."""

    RUNNING = "running"
    FORKS = "forks"
    MEMORIES = "memories"
    NAMED_ELSEWHERE = "named_elsewhere"
    """Another record names them; each ID as `<collection>/<id>`."""
    COMMENTS = "comments"
    """Comments and issues on their entries."""
    CHANGE_SETS = "change_sets"
    RELEASES = "releases"
    LINEAGE = "lineage"
    """Results of other Runs in their lineages."""
    WRITTEN_SINCE = "written_since"
    """A Run written to since the confirmed list, found at the fence."""
    MOVED = "moved"
    """A Run reopened, written to or running since the fence."""
    STARTED_SINCE = "started_since"
    """Runs or batches their batches started since the list."""
    RECORDED_SINCE = "recorded_since"
    """Results recorded since the list."""
    ALREADY_ERASED = "already_erased"
    """Results or scrapped proposals an earlier step of the same erasure already erased."""


type Kept = dict[ErasureKeptKind, tuple[str, ...]]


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
    backup: str | None
    """The database backup the caller took right before; `None` when none was named, as a
    removal in the app names none. Accepted until rollout (Johannes, 4 Nov 06:51: "Yes"); after
    rollout a named backup is required."""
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
    boundary: dict[ThreadId, int]
    """Each Run's last entry the confirmed list holds: the fence closes on exactly that one,
    so an entry written since refuses (Sol r2 S7)."""
    proposals: tuple[str, ...] = ()
    """The scrapped change sets the Runs themselves proposed, by ID: module B erases them with
    the Runs (Johannes, 3 Nov 23:42: "remove that accident of a run completely")."""
    closed: tuple[ThreadId, ...] = ()
    """The Runs this erasure closes or closed, written before each close; reopen them after a
    refusal."""
    fenced: dict[ThreadId, int] = field(default_factory=dict)
    """Each closed Run's last entry once fenced: a Run that moved on since is never erased
    (Sol r2 S8)."""
    kept: Kept = field(default_factory=dict)
    """What kept the Runs, by kind, when it was refused."""

    @property
    def runs(self) -> tuple[ThreadId, ...]:
        """Sub-Runs first, then the roots: the order they are closed and removed in."""
        return (*self.sub_runs, *self.roots)
