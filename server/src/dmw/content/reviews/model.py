"""Review decisions: one record per curator and exact change-set head (reviews.md R-1)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetEvent
from dmw.content.reviews.shape_violations import NO_SHAPE_VIOLATIONS
from dmw.content.term_alignment.upstream_changes import RETIRED_KINDS
from dmw.kernel.ids import TypedIdentifier

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.content.conflicts.model import (
        ConflictCheckId,
        ConflictCheckRun,
        ConflictLevel,
        FindingItem,
    )
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.project_items import ChangeSetView, CheckRunId
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.reviews.shape_violations import ShapeViolations
    from dmw.content.reviews.subjects import ReviewSubject
    from dmw.content.versions.semantic_versions import VersionBump
    from dmw.kernel.checks import CheckFinding, CheckStatus
    from dmw.kernel.ids import ChangeSetId, ItemId, UserId
    from dmw.kernel.refs import GitObjectId, ThreadEntryRef


@final
class ReviewDecisionId(TypedIdentifier):
    __slots__ = ()


class ReviewDecisionKind(StrEnum):
    APPROVE = "approve"
    REQUEST_CHANGES = "request_changes"
    SCRAP = "scrap"
    MERGE = "merge"

    @property
    def change_set_event(self) -> ChangeSetEvent | None:
        """The change-set transition the decision makes; `None` for an approval."""
        return _EVENT_OF_DECISION.get(self)

    @property
    def needs_comment(self) -> bool:
        """Every outcome is recorded with its reason (FR-VERSION-3); only an approval may
        come without one. Who approved a merge is recorded apart (`merge_approvers`)."""
        return self is not ReviewDecisionKind.APPROVE


_EVENT_OF_DECISION: Final[Mapping[ReviewDecisionKind, ChangeSetEvent]] = MappingProxyType(
    {
        ReviewDecisionKind.REQUEST_CHANGES: ChangeSetEvent.SEND_BACK,
        ReviewDecisionKind.SCRAP: ChangeSetEvent.SCRAP,
        ReviewDecisionKind.MERGE: ChangeSetEvent.MERGE,
    }
)
REVIEW_OUTCOMES: Final = frozenset(_EVENT_OF_DECISION.values())
"""The change-set transitions that are a review's outcome: sent back, scrapped, merged
(ADR-0026-D4)."""


@dataclass(frozen=True, slots=True)
class OpenFindings:
    """What at a head is not fine: missing runs, failing checks, conflicts (R-3)."""

    check_run_missing: bool
    failing_check_ids: tuple[str, ...]
    not_runnable_check_ids: tuple[str, ...]
    conflict_check_missing: bool
    conflict_finding_count: int
    open_candidate_count: int = 0
    """Open candidate proposals at or above the review threshold (curation-ui.md CU-6)."""
    unchecked_question_ids: tuple[str, ...] = ()
    """The model's competency questions the change set adds or changes that are
    `not_checked`: they ask, they check nothing (R-3, D-2)."""

    @property
    def any(self) -> bool:
        return (
            self.open_candidate_count > 0
            or bool(self.unchecked_question_ids)
            or self.check_run_missing
            or self.conflict_check_missing
            or bool(self.failing_check_ids)
            or bool(self.not_runnable_check_ids)
            or self.conflict_finding_count > 0
        )


@dataclass(frozen=True, slots=True)
class ContradictingItem:
    """An item the change set leaves as it is that states what a failing consistency check is
    about: an individual in contradiction with the head's data model (R-3)."""

    item: FindingItem
    findings: tuple[CheckFinding, ...]
    """The failing consistency findings about what it states: what in it contradicts."""
    pinned: bool
    """An upstream pin names it, so only the import that moves the pin removes it."""

    @property
    def retirable(self) -> bool:
        """The change set may remove it as it stands: a kind an import may retire
        (`upstream_changes`), which no pin names."""
        return self.item.kind in RETIRED_KINDS and not self.pinned


@dataclass(frozen=True, slots=True)
class MergeBlocks:
    """What no acknowledgement merges at a head (R-3): a logically inconsistent model (Q-40,
    2026-10-20) and shapes violations the change introduces (Q-40 revised, 2026-10-29)."""

    inconsistency_check_ids: tuple[str, ...]
    shape_violations: ShapeViolations
    unchecked: bool = False
    """No check run covers the head, so it cannot show it is consistent."""
    contradicting_items: tuple[ContradictingItem, ...] = ()
    """With a failing consistency check, the items the change set leaves as they are that
    state what it is about, most contradictions first: what to revise or retire. Only the
    review page reads them (`head_findings`)."""

    @property
    def any(self) -> bool:
        return self.unchecked or bool(self.inconsistency_check_ids) or self.shape_violations.blocks


NO_MERGE_BLOCKS: Final = MergeBlocks(
    inconsistency_check_ids=(), shape_violations=NO_SHAPE_VIOLATIONS
)


@dataclass(frozen=True, slots=True)
class MergeAcknowledgement:
    """What the merging curator accepted knowingly: the exact runs, and what was open."""

    check_run_id: CheckRunId | None
    conflict_check_id: ConflictCheckId | None
    note: str
    open_findings: OpenFindings


_NO_ITEM_BUMPS: Final[Mapping[ItemId, VersionBump]] = MappingProxyType({})


@dataclass(frozen=True, slots=True)
class ReleaseNote:
    """What the person merging confirms for the version labels (ADR-0033 D3):
    the change line, how big the change is for the
    project content as a whole, and for each modified item. Optional; the merge reason stays
    the record. A subject without a confirmed bump gets DMW's proposal."""

    note: str
    version_bump: VersionBump | None
    item_bumps: Mapping[ItemId, VersionBump] = _NO_ITEM_BUMPS


@dataclass(frozen=True, slots=True)
class ThreadAnswer:
    """The Thread answer that carries a decision (ADR-0026, option A): its key, so that a
    repeated answer is decided once, and the request it answers, the only one module C
    records it for."""

    key: str
    request: ThreadEntryRef


@dataclass(frozen=True, slots=True)
class ReviewDecision:
    decision_id: ReviewDecisionId
    change_set_id: ChangeSetId
    reviewed_head: GitObjectId
    reviewer: UserId
    kind: ReviewDecisionKind
    covered_items: frozenset[ItemLocation]
    """The touched items the reviewer curated when deciding."""
    comment: str
    acknowledgement: MergeAcknowledgement | None
    at: datetime
    reviewer_grants: tuple[str, ...] = ()
    """Module A's IDs of the curator assignments that let the reviewer decide (Q-67). The
    decision keeps counting after one is removed; A's permission history tells who
    granted it and when. Empty where no curation was needed."""
    release: ReleaseNote | None = None
    """For a merge: its release note, if the curator wrote one."""
    thread_answer: ThreadAnswer | None = None
    """The Thread answer that carried the decision; `None` for one made outside a step."""

    @property
    def answer_key(self) -> str | None:
        return self.thread_answer.key if self.thread_answer is not None else None


@dataclass(frozen=True, slots=True)
class ItemCoverage:
    """Who approved one touched item on the current head."""

    item: ItemLocation
    approved_by: tuple[UserId, ...]


@dataclass(frozen=True, slots=True)
class ReviewSummary:
    """Derived from the decisions, never stored (R-4)."""

    head: GitObjectId
    coverage: tuple[ItemCoverage, ...]
    uncovered: tuple[ItemLocation, ...]
    latest_by_reviewer: tuple[ReviewDecision, ...]
    """Each reviewer's newest decision, newest first."""
    caller_curates: frozenset[ItemLocation]
    """The touched items the caller curates: what they may decide on and mark (R-1)."""
    caller_covered: frozenset[ItemLocation]
    """What the caller's approval counts for (R-2): without their own executable items where
    four eyes apply."""
    caller_can_merge: bool
    """The caller curates a touched item or merges their own work, and with what their
    coverage counts for every item is covered."""
    caller_own_work: frozenset[ItemLocation] = frozenset()
    """The touched items the caller covers by merging their own work (ADR-0028 amendment of
    14 Dec), without curating them: a merge counts it, no approval or mark does."""
    caller_uncovered: tuple[ItemLocation, ...] = ()
    """The touched items still without a counted approval once the caller merges, with what
    their coverage and own work count for: what other curators must approve first."""


class NextStep(StrEnum):
    """What to do now at a head, in the order merge admission refuses (R-1 to R-3)."""

    CHECK = "check"
    """Check it again: no check ran on the head, which blocks until one has (R-3)."""
    BLOCKED = "blocked"
    """Send it back: a block no confirmation overrides."""
    APPROVALS = "approvals"
    """Other curators approve first."""
    CONFIRM = "confirm"
    """Merge, confirming the open findings once with a reason."""
    MERGE = "merge"


@dataclass(frozen=True, slots=True)
class OpenDecisions:
    """What merge admission leaves the caller to do next at a head, and only that: unmarked
    units and findings shown only to look at are reading, not decisions (3 Dec). One step at a
    time: a check or a block comes before the confirmation it would make moot (the review page
    said "2 open decisions" where one check settled both)."""

    next_step: NextStep
    approval_items: tuple[ItemLocation, ...]
    """Items still waiting for another curator's approval once the caller merges."""


@dataclass(frozen=True, slots=True)
class ReviewView:
    """A change set as its review page shows it (reviews.md R-1 to R-5)."""

    change_set: ChangeSetView
    conflict_check: ConflictCheckRun | None
    """The latest conflict check on the head; `None` if it has not run."""
    decisions: tuple[ReviewDecision, ...]
    """Every decision, newest first."""
    summary: ReviewSummary
    open_findings: OpenFindings
    maximum_comment_characters: int
    """The longest comment or reason a decision takes (`content.maximum_comment_characters`)."""
    subject: ReviewSubject | None = None
    """The Thread step that decides it, where its review is answered (ADR-0026-D3)."""
    merge_blocks: MergeBlocks | None = NO_MERGE_BLOCKS
    """What blocks a merge of the head; nothing once the change set no longer merges;
    `None` when the reader asked without (`ReviewService.review_view`)."""


@dataclass(frozen=True, slots=True)
class AcknowledgementRequest:
    """What a merging curator says they saw (R-3)."""

    check_run_id: CheckRunId | None
    conflict_check_id: ConflictCheckId | None
    note: str
    replays_recorded_history: bool = False
    """A seed's replay of a merge its history records (ADR-0027): its shapes violations are
    acknowledged as the recorded merge accepted them, since the replay checks recorded
    versions on today's process graph. Only who may restore recorded reviews says so."""


class ReviewListView(StrEnum):
    OPEN = "open"
    TO_REVIEW = "to_review"
    MERGED = "merged"


@dataclass(frozen=True, slots=True)
class ReviewListEntry:
    """One row of the review list (R-9)."""

    record: ChangeSetRecord
    head: GitObjectId
    touched_count: int
    uncovered_count: int
    check_status: CheckStatus | None
    process_graph_not_checked: bool
    """The head's run left the process graph's checks out, which `check_status` doesn't say."""
    conflict_counts: Mapping[ConflictLevel, int] | None
    caller_covered: frozenset[ItemLocation]
    caller_approved_head: bool
    last_decision_at: datetime | None
    subject: ReviewSubject | None = None
    """The Thread step that decides it, where its review is answered (ADR-0026-D3)."""
