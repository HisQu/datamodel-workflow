"""Spec: the approvals that let a change set merge are each curator's approvals of exactly
the merged head, made before the merge (reviews.md R-2; the merge record's `merge_approvers`
and the merge's provenance, K-3, read the same rule). An approval of an earlier head, one
after the merge and a request for changes never count; a curator who approved twice counts
once, by their first approval, among the approvers, while the merge's provenance names every
approval, since each counted its own coverage (merge graphs @3). Fictional IDs only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Final

from dmw.content.public.reviews import (
    ReviewDecision,
    ReviewDecisionId,
    ReviewDecisionKind,
    merge_approvals,
)
from dmw.content.reviews.rules import head_approvals, merge_decision
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId

CHANGE_SET: Final = ChangeSetId.generate()
ANNA, BEN, CARL = UserId.generate(), UserId.generate(), UserId.generate()
EARLIER, MERGED = GitObjectId("1" * 40), GitObjectId("2" * 40)
AT: Final = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)


def _decision(
    kind: ReviewDecisionKind, reviewer: UserId, head: GitObjectId, minute: int
) -> ReviewDecision:
    return ReviewDecision(
        decision_id=ReviewDecisionId.generate(),
        change_set_id=CHANGE_SET,
        reviewed_head=head,
        reviewer=reviewer,
        kind=kind,
        covered_items=frozenset(),
        comment="" if kind is ReviewDecisionKind.APPROVE else "Fictional reason.",
        acknowledgement=None,
        at=AT + timedelta(minutes=minute),
    )


def test_only_approvals_of_the_merged_head_before_the_merge_count_once_per_curator() -> None:
    approve, request = ReviewDecisionKind.APPROVE, ReviewDecisionKind.REQUEST_CHANGES
    earlier_head = _decision(approve, CARL, EARLIER, 1)
    sent_back = _decision(request, CARL, EARLIER, 2)
    ben_first = _decision(approve, BEN, MERGED, 3)
    anna = _decision(approve, ANNA, MERGED, 4)
    ben_again = _decision(approve, BEN, MERGED, 5)
    merge = _decision(ReviewDecisionKind.MERGE, ANNA, MERGED, 6)
    after_merge = _decision(approve, CARL, MERGED, 7)
    decisions = (after_merge, merge, ben_again, anna, ben_first, sent_back, earlier_head)

    assert merge_decision(decisions, MERGED) == merge
    assert merge_decision(decisions, EARLIER) is None
    assert merge_approvals(merge, decisions) == (ben_first, anna)
    assert head_approvals(merge, decisions) == (ben_first, anna, ben_again)
