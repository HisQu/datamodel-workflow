"""What module D takes from a merged change set (K-3, extended; built provisionally,
awaiting acceptance): the merge's facts come from module B's record, with a check run only
if it checked the head that was merged and each approval only if it approved that head, each
approval and the merge itself with the versions at that head of the changed items their
decisions recorded covering, and a
change set that is not merged has no merge. Fictional IDs only."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Final

import pytest

from dmw.content.public.project import CheckRun, CheckRunId, ItemLocation, ProjectItemKind
from dmw.content.public.reviews import ReviewDecision, ReviewDecisionId, ReviewDecisionKind
from dmw.content.public.versioning import (
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetRecord,
    ChangeSetState,
)
from dmw.data import MergeFacts, RecordedApproval
from dmw.kernel.checks import CheckKind, CheckReport, CheckResult, CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

PROJECT: Final = ProjectId.generate()
COLLECTION: Final = CollectionId.generate()
AUTHOR, CURATOR = UserId.generate(), UserId.generate()
AT: Final = datetime(2026, 11, 30, 16, 0, tzinfo=UTC)
BASE, HEAD, MERGED = (GitObjectId(digit * 40) for digit in "123")
PROMPT, TOOL, REMOVED = (
    ItemLocation(kind=kind, item_id=ItemId.generate())
    for kind in (ProjectItemKind.PROMPT, ProjectItemKind.TOOL, ProjectItemKind.SKILL)
)
AT_HEAD: Final = {
    item.item_id: VersionRef(item_id=item.item_id, version=GitObjectId(digit * 40))
    for item, digit in ((PROMPT, "4"), (TOOL, "5"))
}
"""The covered items' versions at the merged head; the head removed the skill."""


def _merged() -> ChangeSetRecord:
    return ChangeSetRecord(
        change_set_id=ChangeSetId.generate(),
        collection_id=COLLECTION,
        title="A fictional change",
        target_branch_name="main",
        base_commit=BASE,
        state=ChangeSetState.MERGED,
        revision=2,
        opened_by=AUTHOR,
        opened_at=AT - timedelta(hours=2),
        merge=ChangeSetMergeFacts(change_set_head=HEAD, merge_commit=MERGED),
        history=(
            ChangeSetHistoryEntry(
                event=ChangeSetEvent.MERGE, actor=CURATOR, at=AT, reason="Checks pass."
            ),
        ),
    )


def _check_run(record: ChangeSetRecord, commit: GitObjectId) -> CheckRun:
    result = CheckResult(
        check_id="consistency",
        kind=CheckKind.CONSISTENCY,
        status=CheckStatus.PASSED,
        summary="No contradiction.",
        cannot_run_reason=None,
        findings=(),
        finding_count=0,
        solution_count=None,
    )
    return CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=record.change_set_id,
        version=CollectionVersionRef(COLLECTION, commit),
        ran_at=AT - timedelta(minutes=5),
        report=CheckReport(
            engine="fictional", asserted_triple_count=1, inferred_triple_count=None, results=()
        ),
        process_report=CheckReport(
            engine="fictional",
            asserted_triple_count=1,
            inferred_triple_count=None,
            results=(result,),
        ),
    )


def _approval(
    record: ChangeSetRecord,
    head: GitObjectId,
    covered: frozenset[ItemLocation] = frozenset(),
    kind: ReviewDecisionKind = ReviewDecisionKind.APPROVE,
) -> ReviewDecision:
    return ReviewDecision(
        decision_id=ReviewDecisionId.generate(),
        change_set_id=record.change_set_id,
        reviewed_head=head,
        reviewer=AUTHOR if head == BASE else CURATOR,
        kind=kind,
        covered_items=covered,
        comment="",
        acknowledgement=None,
        at=AT - timedelta(minutes=30),
    )


def test_a_merge_is_who_merged_which_head_into_which_version_with_its_checks() -> None:
    record = _merged()
    facts = MergeFacts.of(record, PROJECT, _check_run(record, HEAD), (), merge=None, at_head={})
    assert (facts.base, facts.head, facts.merged) == tuple(
        str(CollectionVersionRef(COLLECTION, commit)) for commit in (BASE, HEAD, MERGED)
    )
    assert (facts.curator, facts.merged_at, facts.project_id) == (str(CURATOR), AT, str(PROJECT))
    ((run,),) = (facts.check_runs,)
    assert [(result.check_id, result.status) for result in run.results] == [
        ("consistency", CheckStatus.PASSED)
    ]


def test_a_check_run_of_another_head_is_not_the_merges() -> None:
    record = _merged()
    assert (
        MergeFacts.of(
            record, PROJECT, _check_run(record, BASE), (), merge=None, at_head={}
        ).check_runs
        == ()
    )


def test_a_merge_names_each_approval_of_the_merged_head_and_no_other() -> None:
    record = _merged()
    approval = _approval(record, HEAD)
    facts = MergeFacts.of(
        record, PROJECT, None, (_approval(record, BASE), approval), merge=None, at_head={}
    )
    assert facts.approvals == (
        RecordedApproval(
            approval_id=str(approval.decision_id),
            curator=str(CURATOR),
            approved_at=approval.at,
        ),
    )


def test_each_approval_and_the_merge_name_the_changed_items_their_decisions_covered() -> None:
    """Review gap F2 (10 Dec): which approval covers which changed item's version at the
    head, and what only the merge covered, so an approval of the same head that covers
    another item is no cover. A removed item has no version there to name."""
    record = _merged()
    approval = _approval(record, HEAD, frozenset({TOOL}))
    merge = _approval(record, HEAD, frozenset({PROMPT, TOOL, REMOVED}), ReviewDecisionKind.MERGE)
    facts = MergeFacts.of(record, PROJECT, None, (approval,), merge=merge, at_head=AT_HEAD)
    prompt, tool = (str(AT_HEAD[item.item_id]) for item in (PROMPT, TOOL))
    assert [a.covered for a in facts.approvals] == [(tool,)]
    assert facts.merge_covered == tuple(sorted((prompt, tool)))


def test_a_merge_decision_of_another_head_covers_nothing() -> None:
    record = _merged()
    merge = _approval(record, BASE, frozenset({PROMPT}), ReviewDecisionKind.MERGE)
    facts = MergeFacts.of(record, PROJECT, None, (), merge=merge, at_head=AT_HEAD)
    assert facts.merge_covered == ()


def test_a_change_set_that_is_not_merged_has_no_merge() -> None:
    record = replace(_merged(), state=ChangeSetState.OPEN, merge=None, history=())
    with pytest.raises(DmwError) as raised:
        MergeFacts.of(record, PROJECT, None, (), merge=None, at_head={})
    assert raised.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
