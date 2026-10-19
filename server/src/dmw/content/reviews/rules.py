"""The review rules as pure functions (reviews.md R-1 to R-4).

What counts for a merge, what is open at a head, and the summary a review page shows. The
service gathers the inputs and enforces the outcomes; nothing here reads or writes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.model import ConflictLevel
from dmw.content.reviews.model import (
    ItemCoverage,
    OpenFindings,
    ReviewDecisionKind,
    ReviewSummary,
)
from dmw.kernel.checks import CheckKind, CheckStatus

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.conflicts.model import ConflictCheckRun
    from dmw.content.model.project_items import CheckRun
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.reviews.model import ReviewDecision
    from dmw.kernel.ids import UserId
    from dmw.kernel.refs import GitObjectId


_APPROVING: Final = frozenset({ReviewDecisionKind.APPROVE, ReviewDecisionKind.MERGE})
"""Merging is the merging curator's approval of the items they cover (R-2)."""


def open_findings(
    check_run: CheckRun | None, conflict_check: ConflictCheckRun | None
) -> OpenFindings:
    """What needs an acknowledgement at a head (R-3, Q-40's least committal option)."""
    results = check_run.report.results if check_run is not None else ()
    return OpenFindings(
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
    )


def inconsistency_check_ids(check_run: CheckRun | None) -> tuple[str, ...]:
    """Failing consistency checks at a head: a logically inconsistent model, which blocks a
    merge outright (Q-40, decided 2026-10-20). Other open findings need an
    acknowledgement."""
    if check_run is None:
        return ()
    return tuple(
        result.check_id
        for result in check_run.report.results
        if result.kind is CheckKind.CONSISTENCY and result.status is CheckStatus.FAILED
    )


def uncovered_items(
    touched: Sequence[ItemLocation],
    decisions: Sequence[ReviewDecision],
    head: GitObjectId,
    *,
    merger_covered: frozenset[ItemLocation],
) -> tuple[ItemLocation, ...]:
    """Touched items no approval (or merge) on `head`, nor the merger, covers (R-2)."""
    covered = set(merger_covered)
    for decision in decisions:
        if decision.kind in _APPROVING and decision.reviewed_head == head:
            covered |= decision.covered_items
    return tuple(item for item in touched if item not in covered)


def review_summary(
    touched: Sequence[ItemLocation],
    decisions: Sequence[ReviewDecision],
    head: GitObjectId,
    *,
    caller_covered: frozenset[ItemLocation],
) -> ReviewSummary:
    coverage = tuple(
        ItemCoverage(
            item=item,
            approved_by=tuple(
                dict.fromkeys(
                    decision.reviewer
                    for decision in decisions
                    if decision.kind in _APPROVING
                    and decision.reviewed_head == head
                    and item in decision.covered_items
                )
            ),
        )
        for item in touched
    )
    latest: dict[UserId, ReviewDecision] = {}
    for decision in sorted(decisions, key=lambda decision: decision.at, reverse=True):
        latest.setdefault(decision.reviewer, decision)
    uncovered = uncovered_items(touched, decisions, head, merger_covered=frozenset())
    return ReviewSummary(
        head=head,
        coverage=coverage,
        uncovered=uncovered,
        latest_by_reviewer=tuple(latest.values()),
        caller_covered=caller_covered,
        caller_can_merge=bool(caller_covered)
        and not uncovered_items(touched, decisions, head, merger_covered=caller_covered),
    )
