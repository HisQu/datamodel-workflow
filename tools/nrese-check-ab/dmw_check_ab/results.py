"""What each side answers and what it cost, as plain typed records the two sides, the
comparison and the report share. Both sides' answers are reduced to the same fields, so a
difference is a difference in the engines and not in how they are read."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Cost(Record):
    """One run's resource use. `None` where a side cannot measure it."""

    wall_seconds: float
    cpu_seconds: float | None = None
    peak_mib: float | None = None
    """Peak resident memory of the process (DMW: the runner's working set, Python and
    libraries included; NRESE: the server process's high-water mark in its container)."""
    baseline_mib: float | None = None
    """The same process before the work: DMW's runner after its imports, NRESE's server idle."""


class Verdict(Record):
    """The answer a side gives about one graph, in the terms both can state."""

    consistent: bool | None
    """No contradiction found. DMW: its eight false-headed OWL 2 RL rules. NRESE draft
    check: the RL rules (`logical_consistent`). `None` if the side did not decide."""
    unsatisfiable_classes: tuple[str, ...]
    """Bare IRIs, sorted, without `owl:Nothing`."""
    contradiction_rules: tuple[str, ...] = ()
    """DMW only: the OWL 2 RL rules whose findings made it inconsistent."""
    asserted_triples: int | None = None
    closure_triples: int | None = None
    """DMW: asserted plus inferred, bookkeeping dropped. `None` where a side does not say."""
    inferred_triples: int | None = None
    """Triples the reasoner added to the asserted ones. NRESE: its `inferred` count."""
    complete: bool = True
    """False if the side says it skipped or could not decide something."""
    notes: tuple[str, ...] = ()


class PhaseSeconds(Record):
    name: str
    seconds: float


class SideRun(Record):
    """One side on one case: the answer, the cost, and where the time went if it is known."""

    case_id: str
    side: str
    """`dmw`, `nrese-draft` or `nrese-repository`."""
    verdict: Verdict
    cost: Cost
    phases: tuple[PhaseSeconds, ...] = ()
    detail: str = ""
    failure: str | None = None
