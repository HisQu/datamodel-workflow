"""The review rules as pure functions (reviews.md R-1 to R-4).

What counts for a merge, what is open at a head, and the summary a review page shows. The
service gathers the inputs and enforces the outcomes; nothing here reads or writes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.model import ConflictLevel
from dmw.content.process.graph.item_classes import PROCESS_CHECK_TRIGGERS
from dmw.content.project.check_requests import check_key
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.reviews.model import (
    NO_MERGE_BLOCKS,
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
    from collections.abc import Callable, Collection, Sequence

    from dmw.content.conflicts.model import ConflictCheckRun
    from dmw.content.domain.project_items import CheckRun
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.reviews.model import ReviewDecision
    from dmw.kernel.checks import CheckResult
    from dmw.kernel.ids import UserId
    from dmw.kernel.refs import GitObjectId


_APPROVING: Final = frozenset({ReviewDecisionKind.APPROVE, ReviewDecisionKind.MERGE})
"""Merging is the merging curator's approval of the items they cover (R-2)."""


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
    questions without an expected answer are asked on demand by design (PG-4). A run without
    the process checks its touched items need (a replay of recorded history's, PG-3) counts
    as a missing run: a merge acknowledges it."""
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
        check_run_missing=check_run is None
        or (
            check_run.process_report is None
            and any(item.kind in PROCESS_CHECK_TRIGGERS for item in touched)
        ),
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
) -> MergeBlocks:
    """What blocks a merge of the head outright, whatever is acknowledged (R-3): failing
    consistency checks of the model (Q-40, decided 2026-10-20), shapes violations of the
    model or the process graph that the base `base_run` did not have (Q-40 revised
    2026-10-29), and test data that held at the base and fails at the head (D-3); `None`
    for it compares with an empty base. Other open findings need an
    acknowledgement, failing process consistency checks among them (PG-3). No check run
    blocks nothing here: it needs the acknowledgement."""
    if check_run is None:
        return NO_MERGE_BLOCKS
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


def _process_results(run: CheckRun | None) -> tuple[CheckResult, ...]:
    report = run.process_report if run is not None else None
    return report.results if report is not None else ()


type SecondReviewerRequired = Callable[[UserId], bool]
"""Module A's four-eyes answer per author (accounts.md ST-2): whether their own coverage of
the executable items of a change set they wrote does not count (R-2)."""


def every_author(_author: UserId) -> bool:
    """The strict answer, for a reader that did not ask module A."""
    return True


def no_author(_author: UserId) -> bool:
    """Four eyes do not apply."""
    return False


@dataclass(frozen=True, slots=True)
class ReviewRestrictions:
    authors: frozenset[UserId] = frozenset()
    executable_skills: frozenset[ItemLocation] = frozenset()

    def is_executable(self, item: ItemLocation) -> bool:
        return item.kind is ProjectItemKind.TOOL or item in self.executable_skills


_NO_RESTRICTIONS: Final = ReviewRestrictions()


def counted_coverage(
    covered: frozenset[ItemLocation], reviewer: UserId | None, *, restrictions: ReviewRestrictions
) -> frozenset[ItemLocation]:
    """What a reviewer's coverage counts for: never the executable items of a change set
    they wrote, where four eyes apply. `restrictions.authors` is empty where they do not;
    `reviewer` is `None` for a reader no one named."""
    if reviewer not in restrictions.authors:
        return covered
    return frozenset(item for item in covered if not restrictions.is_executable(item))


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


def merge_approvers(
    merge: ReviewDecision, decisions: Sequence[ReviewDecision]
) -> tuple[UserId, ...]:
    """Who approved exactly the merged head before the merge, in the order they did: the
    approvals `uncovered_items` counted for it, also one its reviewer later followed with
    another decision. Empty when nobody did: the merge was then the merging curator's own
    approval (R-2), and the record must not say otherwise."""
    approvals = sorted(
        (
            decision
            for decision in decisions
            if decision.kind is ReviewDecisionKind.APPROVE
            and decision.reviewed_head == merge.reviewed_head
            and decision.at <= merge.at
        ),
        key=lambda decision: decision.at,
    )
    return tuple(dict.fromkeys(decision.reviewer for decision in approvals))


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
    """What the caller must still decide before this head merges, as admission refuses it:
    a block, the approvals of other curators, the one confirmation (`blocked`: the served
    merge blocks, maintained items included)."""
    if blocked:
        step = NextStep.BLOCKED
    elif not summary.caller_can_merge:
        step = NextStep.APPROVALS
    else:
        step = NextStep.CONFIRM if findings.any else NextStep.MERGE
    return OpenDecisions(
        blocked=blocked,
        confirmation=findings.any,
        covered_findings=(
            findings.conflict_finding_count
            + len(findings.failing_check_ids)
            + len(findings.not_runnable_check_ids)
            + findings.open_candidate_count
            + int(findings.check_run_missing)
            + int(findings.conflict_check_missing)
        ),
        covered_questions=len(findings.unchecked_question_ids),
        approval_items=summary.caller_uncovered,
        next_step=step,
    )


def approvals_missing(
    uncovered: Sequence[ItemLocation], *, restrictions: ReviewRestrictions
) -> DmwError:
    """The refusal of a merge that leaves `uncovered` items without approval (R-2)."""
    second_reviewer = [
        item for item in uncovered if restrictions.is_executable(item) and restrictions.authors
    ]
    message = "Every touched item needs an approval by one of its curators on this head."
    if second_reviewer:
        message += " Executable items need an approval the project's rules count for them."
    return DmwError(
        ErrorCode.REVIEW_APPROVALS_MISSING,
        message,
        details={
            "uncovered_items": [
                {"kind": item.kind.value, "item_id": str(item.item_id)} for item in uncovered
            ],
            "second_reviewer_items": [str(item.item_id) for item in second_reviewer],
        },
    )
