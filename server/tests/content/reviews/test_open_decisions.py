"""What merge admission leaves the caller to do next, as module B says it for the review's
decision bar (3 Dec, IM-DATA-MODEL; Johannes, 11:10: "do i need to go through 62 manually"): a
check or a block, the approvals other curators still owe once the caller merges, and the one
confirmation. Pure; fictional IDs."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from dmw.content.project.item_kinds import ItemLocation, ProjectItemKind
from dmw.content.reviews.model import NextStep, OpenFindings
from dmw.content.reviews.rules import open_decisions, review_summary
from dmw.kernel.ids import ItemId, UserId
from dmw.kernel.refs import GitObjectId

HEAD: Final = GitObjectId("3" * 40)
ADA: Final = UserId.generate()
NOTHING_OPEN: Final = OpenFindings(
    check_run_missing=False,
    failing_check_ids=(),
    not_runnable_check_ids=(),
    conflict_check_missing=False,
    conflict_finding_count=0,
)


def _item(kind: ProjectItemKind) -> ItemLocation:
    return ItemLocation(kind=kind, item_id=ItemId.generate())


def test_own_routine_work_beside_an_item_another_curator_approves_leaves_one_approval() -> None:
    """Sol r2: the web counted 2 here (uncovered minus curator coverage), admission needs 1."""
    own, other = _item(ProjectItemKind.WORKFLOW), _item(ProjectItemKind.ONTOLOGY_MODULE)
    summary = review_summary([own, other], [], HEAD, ADA, frozenset(), frozenset({own}))

    decisions = open_decisions(summary, NOTHING_OPEN, blocked=False)

    assert summary.caller_can_merge is False  # what the served merge action refuses on
    assert decisions.approval_items == (other,)
    assert decisions.next_step is NextStep.APPROVALS


def test_open_findings_lead_to_the_one_confirmation_and_none_to_the_merge() -> None:
    module = _item(ProjectItemKind.ONTOLOGY_MODULE)
    summary = review_summary([module], [], HEAD, ADA, frozenset({module}))
    findings = replace(NOTHING_OPEN, failing_check_ids=("consistency@a",), conflict_finding_count=2)

    assert open_decisions(summary, findings, blocked=False).next_step is NextStep.CONFIRM
    assert open_decisions(summary, NOTHING_OPEN, blocked=False).next_step is NextStep.MERGE


def test_a_block_comes_before_approvals_and_an_unchecked_head_before_a_send_back() -> None:
    own, other = _item(ProjectItemKind.WORKFLOW), _item(ProjectItemKind.ONTOLOGY_MODULE)
    summary = review_summary([own, other], [], HEAD, ADA, frozenset(), frozenset({own}))

    assert open_decisions(summary, NOTHING_OPEN, blocked=True).next_step is NextStep.BLOCKED
    # R-3: a head no check ran on is checked first; sending it back would revise nothing.
    unchecked = replace(NOTHING_OPEN, check_run_missing=True)
    assert open_decisions(summary, unchecked, blocked=True).next_step is NextStep.CHECK


def test_a_question_without_an_expected_answer_asks_the_one_confirmation() -> None:
    """#241: a change that brings only a new question still asks the merge's confirmation."""
    module = _item(ProjectItemKind.COMPETENCY_QUESTION)
    summary = review_summary([module], [], HEAD, ADA, frozenset({module}))
    findings = replace(NOTHING_OPEN, unchecked_question_ids=("question@a",))

    assert open_decisions(summary, findings, blocked=False).next_step is NextStep.CONFIRM
