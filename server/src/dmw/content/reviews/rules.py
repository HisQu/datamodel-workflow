"""The review rules as pure functions (reviews.md R-1 to R-4).

What counts for a merge, what is open at a head, and the summary a review page shows. The
service gathers the inputs and enforces the outcomes; nothing here reads or writes.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.model import ConflictLevel
from dmw.content.project.check_requests import check_key
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.reviews.actions import ReviewActionName
from dmw.content.reviews.model import (
    NO_MERGE_BLOCKS,
    ContradictingItem,
    ItemCoverage,
    MergeBlocks,
    NextStep,
    OpenDecisions,
    OpenFindings,
    ReviewDecisionKind,
    ReviewSummary,
)
from dmw.content.reviews.shape_violations import broken_test_data, shape_violations
from dmw.kernel.checks import CheckKind, CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Mapping, Sequence

    from dmw.content.conflicts.item_usage import ItemUsage
    from dmw.content.conflicts.model import ConflictCheckRun
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.reviews.model import ReviewDecision
    from dmw.kernel.checks import CheckFinding, CheckResult
    from dmw.kernel.config import ChangeKind
    from dmw.kernel.ids import ItemId, UserId
    from dmw.kernel.refs import GitObjectId


_APPROVING: Final = frozenset({ReviewDecisionKind.APPROVE, ReviewDecisionKind.MERGE})
"""Merging is the merging curator's approval of the items they cover (R-2)."""
_UNCHECKED: Final = replace(NO_MERGE_BLOCKS, unchecked=True)


def open_findings(
    check_run: CheckRun | None,
    conflict_check: ConflictCheckRun | None,
    *,
    open_candidate_count: int = 0,
    touched: Collection[ItemLocation] = (),
) -> OpenFindings:
    """What needs an acknowledgement at a head (R-3, Q-40's least committal option): among
    them the model's `not_checked` questions of `touched`, the items the change set changes
    (D-2). A question it leaves alone counted once, when it was added; the process graph's
    questions without an expected answer are asked on demand by design (PG-4)."""
    results = check_run.results if check_run is not None else ()
    changed_questions = {
        item.item_id for item in touched if item.kind is ProjectItemKind.COMPETENCY_QUESTION
    }
    return OpenFindings(
        unchecked_question_ids=tuple(
            r.check_id
            for r in (check_run.report.results if check_run is not None else ())
            if r.status is CheckStatus.NOT_CHECKED and check_key(r.check_id) in changed_questions
        ),
        check_run_missing=check_run is None,
        failing_check_ids=tuple(r.check_id for r in results if r.status is CheckStatus.FAILED),
        not_runnable_check_ids=tuple(
            r.check_id for r in results if r.status is CheckStatus.CANNOT_RUN
        ),
        conflict_check_missing=conflict_check is None,
        conflict_finding_count=(
            conflict_check.outcome.counts.get(ConflictLevel.CONFLICT, 0)
            if conflict_check is not None
            else 0
        ),
        open_candidate_count=open_candidate_count,
    )


def merge_blocks(
    check_run: CheckRun | None,
    base_run: CheckRun | None,
    *,
    same_item: Callable[[str], str],
    upstream_terms: Collection[str] = frozenset(),
) -> MergeBlocks:
    """What blocks a merge of the head outright, whatever is acknowledged (R-3): failing
    consistency checks of the model (Q-40, decided 2026-10-20), shapes violations of the
    model or the process graph that the base `base_run` did not have (Q-40 revised
    2026-10-29), and test data that held at the base and fails at the head (D-3); `None`
    for it compares with an empty base. Other open findings need an
    acknowledgement, failing process consistency checks among them (PG-3). A head no check
    run covers blocks: it cannot show it is consistent until its checks ran (D-13; a merge
    asked on it starts them). A model finding about one of `upstream_terms`, the terms an
    upstream owner brings in this change, is theirs and blocks nothing (`shape_violations`)."""
    if check_run is None:
        return _UNCHECKED
    return MergeBlocks(
        inconsistency_check_ids=tuple(
            result.check_id
            for result in check_run.report.results
            if result.kind is CheckKind.CONSISTENCY and result.status is CheckStatus.FAILED
        ),
        # Each report against the same report at the base: a base report that stopped as a
        # whole leaves only its own checks uncompared.
        shape_violations=shape_violations(
            check_run.report.results,
            base_run.report.results if base_run is not None else (),
            same_item=same_item,
            upstream_terms=upstream_terms,
        )
        + shape_violations(
            _process_results(check_run),
            _process_results(base_run),
            same_item=same_item,
        )
        + broken_test_data(
            check_run.report.results, base_run.report.results if base_run is not None else ()
        ),
    )


def contradicted_nodes(check_run: CheckRun) -> Mapping[str, tuple[CheckFinding, ...]]:
    """By IRI, the findings of the model's failing consistency checks about each named node:
    the individuals (or classes) in contradiction (R-3). A blank node, which no item names, is
    left out."""
    found: dict[str, list[CheckFinding]] = {}
    for result in check_run.report.results:
        if result.kind is CheckKind.CONSISTENCY and result.status is CheckStatus.FAILED:
            for finding in result.findings:
                if finding.focus is not None and finding.focus.startswith("<"):
                    found.setdefault(finding.focus[1:-1], []).append(finding)
    return {node: tuple(findings) for node, findings in found.items()}


def contradicting_items(
    stating: Sequence[ItemUsage],
    nodes: Mapping[str, tuple[CheckFinding, ...]],
    *,
    touched: Collection[ItemId],
    pinned: Collection[str],
) -> tuple[ContradictingItem, ...]:
    """The items `stating` the contradicted `nodes` (`stating_items`) that the change set
    leaves as they are, each with the findings about what it states, most first. The touched
    items are the change itself, which the review shows already; `pinned` are the items an
    upstream pin names."""
    found = [
        ContradictingItem(
            item=usage.item,
            findings=tuple(finding for node in sorted(usage.terms) for finding in nodes[node]),
            pinned=str(usage.item.item_id) in pinned,
        )
        for usage in stating
        if usage.item.item_id not in touched
    ]
    return tuple(sorted(found, key=lambda entry: (-len(entry.findings), entry.item.name)))


def _process_results(run: CheckRun | None) -> tuple[CheckResult, ...]:
    report = run.process_report if run is not None else None
    return report.results if report is not None else ()


type SecondReviewerRequired = Callable[[UserId, ChangeKind, ItemLocation], bool]
"""Module A's self-merge answer per author and item (ADR-0028-D1, D3; accounts.md ST-2):
whether their own coverage of an item of a change set they wrote, whose change is of that
class, does not count (R-2)."""


def no_author(_author: UserId, _kind: ChangeKind, _item: ItemLocation) -> bool:
    """No author needs a second reviewer: a system change (MA-C1), or a project whose rules
    let every author's own coverage count."""
    return False


@dataclass(frozen=True, slots=True)
class ReviewRestrictions:
    kept: Mapping[UserId, frozenset[ItemLocation]] = field(default_factory=dict)
    """Per author, the touched items their own coverage does not count for."""
    classes: Mapping[ItemLocation, ChangeKind] = field(default_factory=dict)
    """Each kept item's class of change, which the refusal names."""

    def kept_from(self, reviewer: UserId | None) -> frozenset[ItemLocation]:
        return frozenset() if reviewer is None else self.kept.get(reviewer, frozenset())


_NO_RESTRICTIONS: Final = ReviewRestrictions()


def review_restrictions(
    authors: Collection[UserId],
    classes: Mapping[ItemLocation, ChangeKind],
    second_reviewer_required: SecondReviewerRequired,
) -> ReviewRestrictions:
    """The items each author's coverage does not count for: those whose class of change the
    project's rules keep from them (ADR-0028-D1)."""
    kept = {
        author: frozenset(
            item for item, kind in classes.items() if second_reviewer_required(author, kind, item)
        )
        for author in authors
    }
    return ReviewRestrictions(
        kept={author: items for author, items in kept.items() if items}, classes=classes
    )


def counted_coverage(
    covered: frozenset[ItemLocation], reviewer: UserId | None, *, restrictions: ReviewRestrictions
) -> frozenset[ItemLocation]:
    """What a reviewer's coverage counts for: never the items of a change set they wrote that
    the project's rules keep from them; `reviewer` is `None` for a reader no one named."""
    return covered - restrictions.kept_from(reviewer)


def uncovered_items(
    touched: Sequence[ItemLocation],
    decisions: Sequence[ReviewDecision],
    head: GitObjectId,
    *,
    merger_covered: frozenset[ItemLocation],
    restrictions: ReviewRestrictions = _NO_RESTRICTIONS,
) -> tuple[ItemLocation, ...]:
    """Touched items no approval (or merge) on `head`, nor the merger, covers (R-2). The
    caller counts `merger_covered` already."""
    covered = set(merger_covered)
    for decision in decisions:
        if decision.kind in _APPROVING and decision.reviewed_head == head:
            covered |= counted_coverage(
                decision.covered_items, decision.reviewer, restrictions=restrictions
            )
    return tuple(item for item in touched if item not in covered)


def merge_decision(decisions: Sequence[ReviewDecision], head: GitObjectId) -> ReviewDecision | None:
    """The merge decision recorded on `head`: one per head (`record_decision`)."""
    return next(
        (d for d in decisions if d.kind is ReviewDecisionKind.MERGE and d.reviewed_head == head),
        None,
    )


def head_approvals(
    merge: ReviewDecision, decisions: Sequence[ReviewDecision]
) -> tuple[ReviewDecision, ...]:
    """Every approval of exactly the merged head made before the merge, in the order they
    were made: each counted its own coverage for it (`uncovered_items`), also a curator's
    second approval that covers more than their first."""
    return tuple(
        sorted(
            (
                decision
                for decision in decisions
                if decision.kind is ReviewDecisionKind.APPROVE
                and decision.reviewed_head == merge.reviewed_head
                and decision.at <= merge.at
            ),
            key=lambda decision: decision.at,
        )
    )


def merge_approvals(
    merge: ReviewDecision, decisions: Sequence[ReviewDecision]
) -> tuple[ReviewDecision, ...]:
    """Who approved exactly the merged head before the merge, each by their first approval,
    in the order they did (`head_approvals`), also one its reviewer later followed with
    another decision. Empty when nobody did: the merge was then the merging curator's own
    approval (R-2), and the record must not say otherwise."""
    first: dict[UserId, ReviewDecision] = {}
    for approval in head_approvals(merge, decisions):
        first.setdefault(approval.reviewer, approval)
    return tuple(first.values())


def review_summary(  # noqa: PLR0913, PLR0917 - the review, and the caller's coverage
    touched: Sequence[ItemLocation],
    decisions: Sequence[ReviewDecision],
    head: GitObjectId,
    caller: UserId | None,
    curates: frozenset[ItemLocation],
    own_work: frozenset[ItemLocation] = frozenset(),
    *,
    restrictions: ReviewRestrictions = _NO_RESTRICTIONS,
) -> ReviewSummary:
    """`curates`: the touched items `caller` curates, module A's answer. Four eyes limits
    what their approval counts for, not what they may decide on (R-2). `own_work`: the
    touched items the caller's merge covers as their own routine work (F-A); only a merge
    counts it."""
    counted = counted_coverage(curates, caller, restrictions=restrictions)
    coverage = tuple(
        ItemCoverage(
            item=item,
            approved_by=tuple(
                dict.fromkeys(
                    decision.reviewer
                    for decision in decisions
                    if decision.kind in _APPROVING
                    and decision.reviewed_head == head
                    and item
                    in counted_coverage(
                        decision.covered_items, decision.reviewer, restrictions=restrictions
                    )
                )
            ),
        )
        for item in touched
    )
    latest: dict[UserId, ReviewDecision] = {}
    for decision in sorted(decisions, key=lambda decision: decision.at, reverse=True):
        latest.setdefault(decision.reviewer, decision)
    uncovered = uncovered_items(
        touched, decisions, head, merger_covered=frozenset(), restrictions=restrictions
    )
    left = uncovered_items(
        touched, decisions, head, merger_covered=counted | own_work, restrictions=restrictions
    )
    return ReviewSummary(
        head=head,
        coverage=coverage,
        uncovered=uncovered,
        latest_by_reviewer=tuple(latest.values()),
        caller_curates=curates,
        caller_covered=counted,
        caller_can_merge=bool(curates | own_work) and not left,
        caller_own_work=own_work,
        caller_uncovered=tuple(left),
    )


def open_decisions(
    summary: ReviewSummary, findings: OpenFindings, *, blocked: bool
) -> OpenDecisions:
    """What the caller does next before this head merges, in the order admission refuses it:
    a check or a block, the approvals of other curators, the one confirmation (`blocked`: the
    served merge blocks, maintained items included)."""
    if blocked:
        step = NextStep.CHECK if findings.check_run_missing else NextStep.BLOCKED
    elif not summary.caller_can_merge:
        step = NextStep.APPROVALS
    else:
        step = NextStep.CONFIRM if findings.any else NextStep.MERGE
    return OpenDecisions(next_step=step, approval_items=summary.caller_uncovered)


def approvals_missing(
    uncovered: Sequence[ItemLocation], *, restrictions: ReviewRestrictions
) -> DmwError:
    """The refusal of a merge that leaves `uncovered` items without approval (R-2), naming
    those the project's rules keep from their authors and the class of change that does."""
    kept = frozenset().union(*restrictions.kept.values())
    second_reviewer = [item for item in uncovered if item in kept]
    message = "Every touched item needs an approval by one of its curators on this head."
    if second_reviewer:
        kinds = sorted({restrictions.classes[item].value for item in second_reviewer})
        message += (
            f" In this project the authors of a change may not merge it alone where it is a "
            f"{' or '.join(kinds)} change (ADR-0028): another curator approves those items."
        )
    return DmwError(
        ErrorCode.REVIEW_APPROVALS_MISSING,
        message,
        details={
            "uncovered_items": [
                {"kind": item.kind.value, "item_id": str(item.item_id)} for item in uncovered
            ],
            "second_reviewer_items": [str(item.item_id) for item in second_reviewer],
            "second_reviewer_kinds": {
                str(item.item_id): restrictions.classes[item].value for item in second_reviewer
            },
        },
    )


class BlockGroup(StrEnum):
    """What blocks a merge, grouped by the way it is moved on (R-3, ADR-0044, DV-3)."""

    UNCHECKED = "unchecked"
    INCONSISTENCY = "inconsistency"
    SHAPE_VIOLATIONS = "shape_violations"
    MAINTAINED_ITEMS = "maintained_items"
    DOCUMENT_VIEW = "document_view"


_SEND_BACK, _CHECK = ReviewActionName.REQUEST_CHANGES, ReviewActionName.RERUN_CONFLICT_CHECK
_REMEDIES: Final[Mapping[BlockGroup, tuple[ReviewActionName, ...]]] = MappingProxyType(
    {
        BlockGroup.UNCHECKED: (_CHECK,),
        BlockGroup.INCONSISTENCY: (_SEND_BACK, _CHECK),
        BlockGroup.SHAPE_VIOLATIONS: (_SEND_BACK, _CHECK),
        BlockGroup.MAINTAINED_ITEMS: (_SEND_BACK,),
        BlockGroup.DOCUMENT_VIEW: (_SEND_BACK,),
    }
)


def block_remedies(
    groups: Iterable[BlockGroup],
) -> dict[BlockGroup, tuple[ReviewActionName, ...]]:
    """The review actions that move each blocking group on, beside the fixes its own items
    carry (a retirement, a rebuild, the view's update): the way back is the send-back, which
    carries the report (R-3), and a head is checked again (#336). None merges or acknowledges
    past a block; whether the caller may take one is that action's refusal."""
    return {group: _REMEDIES[group] for group in groups}
