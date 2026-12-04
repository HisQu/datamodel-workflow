"""Impact findings and immutable decisions about an exact corpus change-set head, and the
port through which other modules say what of theirs uses a project's data-model terms."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Literal, Protocol

from dmw.kernel.anchor_impact import AnchorImpact
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content.conflicts.model import TermDependent
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId, SegmentRef, VersionRef


@dataclass(frozen=True, slots=True)
class Dependent:
    """Something resting on an old document or segment, optionally with a quote."""

    module: str
    kind: str
    identifier: str
    anchor: SegmentRef | VersionRef
    quote: str | None
    revision_group: str | None = None
    """Anchors that must all carry before their owning module can make a revision."""


class ImpactDecisionKind(StrEnum):
    CARRY_FORWARD = "carry_forward"
    RE_REVIEW = "re_review"
    RE_RUN = "re_run"
    WITHDRAW = "withdraw"
    KEEP_HISTORICAL = "keep_historical"


@dataclass(frozen=True, slots=True)
class ImpactDecisionRequest:
    identifier: str
    decision: ImpactDecisionKind
    note: str = ""

    def __post_init__(self) -> None:
        if len(self.note) > 2000:
            raise DmwError(ErrorCode.INVALID_VALUE, "A decision note has at most 2000 characters.")


@dataclass(frozen=True, slots=True)
class ImpactAcknowledgement:
    """The merge's explicit acceptance of changed and removed anchors (R-3).

    The acknowledgement rule is built provisionally, awaiting acceptance.
    """

    note: str

    def __post_init__(self) -> None:
        if not self.note.strip() or len(self.note) > 2000:
            raise DmwError(
                ErrorCode.INVALID_VALUE, "An acknowledgement needs 1 to 2000 characters."
            )


@dataclass(frozen=True, slots=True)
class ImpactAcknowledgementRecord:
    change_set_id: ChangeSetId
    head: GitObjectId
    changed: int
    removed: int
    decided_by: UserId
    decided_at: datetime
    note: str
    kind: Literal["acknowledgement"] = "acknowledgement"


@dataclass(frozen=True, slots=True)
class ImpactDecision:
    change_set_id: ChangeSetId
    module: str
    kind: str
    identifier: str
    anchor: str
    impact: AnchorImpact
    decision: ImpactDecisionKind
    new_anchor: str | None
    new_span: tuple[int, int] | None
    decided_by: UserId
    decided_at: datetime
    note: str


type ImpactRecord = ImpactDecision | ImpactAcknowledgementRecord


class DependentSource(Protocol):
    async def dependents_of(
        self, project_id: ProjectId, documents: frozenset[VersionRef]
    ) -> list[Dependent]:
        """Every dependent anchored to one of these old document versions."""
        ...

    async def apply(self, decisions: Sequence[ImpactDecision], report: ImpactReport) -> None:
        """Propose the module's revisions or apply its other recorded decisions. `report`
        is the merged head's report the decisions were selected from."""
        ...


class TermDependentSource(Protocol):
    async def dependents_using(
        self, project_id: ProjectId, terms: frozenset[str]
    ) -> list[TermDependent]:
        """Every dependent of the project that uses one of these data-model terms."""
        ...


@dataclass(frozen=True, slots=True)
class ImpactFinding:
    dependent: Dependent
    impact: AnchorImpact
    new_span: tuple[int, int] | None
    decision: ImpactDecision | None = None


@dataclass(frozen=True, slots=True)
class ImpactReport:
    change_set_id: ChangeSetId
    head: GitObjectId
    documents_changed: int
    findings: tuple[ImpactFinding, ...]

    @property
    def bulk_carry_forward(self) -> tuple[ImpactFinding, ...]:
        """Only complete easy groups. Manual per-anchor decisions can remain staged."""
        blocked = {
            (f.dependent.module, f.dependent.kind, f.dependent.revision_group)
            for f in self.findings
            if f.dependent.revision_group is not None
            and (
                not f.impact.carries_forward
                or (
                    f.decision is not None
                    and f.decision.decision is not ImpactDecisionKind.CARRY_FORWARD
                )
            )
        }
        return tuple(
            f
            for f in self.findings
            if f.impact.carries_forward
            and f.decision is None
            and (f.dependent.module, f.dependent.kind, f.dependent.revision_group) not in blocked
        )

    @property
    def counts(self) -> dict[AnchorImpact, int]:
        tally = Counter(finding.impact for finding in self.findings)
        return {impact: tally[impact] for impact in AnchorImpact}

    @property
    def needs_review(self) -> tuple[ImpactFinding, ...]:
        return tuple(f for f in self.findings if not f.impact.carries_forward)

    @property
    def undecided(self) -> int:
        return sum(f.decision is None for f in self.needs_review)
