"""What an erasure of Runs lists before anything goes: its inventory, which a person confirms by
its digest, the summary the screen counts, and the report of what went (F158 part 3)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.kernel.json_forms.rfc8785 import jcs_digest

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads.run_erasure.operation import ErasureKeptKind, Kept


@dataclass(frozen=True, slots=True, kw_only=True)
class ErasureSummary:
    """What an erasure would take, and what keeps it, counted by kind: what the screen shows
    before a person confirms (Johannes, 3 Nov 23:45: a Run is removed in the app)."""

    runs: int
    """The named Runs and the Runs their batches started."""
    batches: int
    results: int
    proposals: int
    """The scrapped change sets the Runs proposed, which go with them."""
    kept: dict[ErasureKeptKind, int]


@dataclass(frozen=True, slots=True, kw_only=True)
class ErasureInventory:
    project_id: str
    roots: tuple[str, ...]
    sub_runs: tuple[str, ...]
    missing: tuple[str, ...]
    """Named Runs the project does not hold."""
    batches: tuple[str, ...]
    records: dict[str, int]
    """How many records of each kind go with the Runs, by collection."""
    results: tuple[str, ...]
    """Their knowledge data, by result key."""
    proposals: tuple[str, ...] = ()
    """The scrapped change sets the Runs themselves proposed, by ID: they go with the Runs."""
    kept: Kept = field(default_factory=dict)
    """What keeps the Runs, by kind, each by ID."""

    @property
    def erasable(self) -> bool:
        return not self.missing and not self.kept

    def as_json(self) -> dict[str, JsonValue]:
        """What the digest holds; `proposals` only when there are some, so a list without any
        confirms by the same digest as before they were listed."""
        listed: dict[str, JsonValue] = {
            "project_id": self.project_id,
            "roots": list(self.roots),
            "sub_runs": list(self.sub_runs),
            "missing": list(self.missing),
            "batches": list(self.batches),
            "records": dict(self.records),
            "results": list(self.results),
            "kept": {kind.value: list(ids) for kind, ids in self.kept.items()},
        }
        if self.proposals:
            listed["proposals"] = list(self.proposals)
        return listed

    @property
    def digest(self) -> str:
        return jcs_digest(self.as_json())

    @property
    def summary(self) -> ErasureSummary:
        """Counted from what the digest holds, and not part of it."""
        return ErasureSummary(
            runs=len(self.roots) + len(self.sub_runs),
            batches=len(self.batches),
            results=len(self.results),
            proposals=len(self.proposals),
            kept={kind: len(ids) for kind, ids in self.kept.items()},
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ErasureReport:
    digest: str
    runs: int
    results: int
    batches: int
