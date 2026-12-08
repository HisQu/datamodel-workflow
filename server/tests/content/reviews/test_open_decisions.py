"""The decisions merge admission leaves the caller, as module B counts them for the review's
first lines, chip and bar (3 Dec, IM-DATA-MODEL; Johannes, 11:10: "do i need to go through 62
manually"): a block, the approvals other curators still owe once the caller merges, and the one
confirmation, which counts the findings it covers. Pure; fictional IDs."""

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
    assert (decisions.count, decisions.next_step) == (1, NextStep.APPROVALS)


def test_the_one_confirmation_is_one_decision_and_counts_what_it_covers() -> None:
    module = _item(ProjectItemKind.ONTOLOGY_MODULE)
    summary = review_summary([module], [], HEAD, ADA, frozenset({module}))
    findings = OpenFindings(
        check_run_missing=False,
        failing_check_ids=("consistency@a",),
        not_runnable_check_ids=(),
        conflict_check_missing=False,
        conflict_finding_count=2,
    )

    decisions = open_decisions(summary, findings, blocked=False)

    assert (decisions.confirmation, decisions.covered_findings) == (True, 3)
    assert (decisions.count, decisions.next_step) == (1, NextStep.CONFIRM)
    assert open_decisions(summary, NOTHING_OPEN, blocked=False).next_step is NextStep.MERGE


def test_a_block_comes_first_and_still_counts_the_rest() -> None:
    own, other = _item(ProjectItemKind.WORKFLOW), _item(ProjectItemKind.ONTOLOGY_MODULE)
    summary = review_summary([own, other], [], HEAD, ADA, frozenset(), frozenset({own}))

    decisions = open_decisions(summary, NOTHING_OPEN, blocked=True)

    assert (decisions.count, decisions.next_step) == (2, NextStep.BLOCKED)
    # R-3: a head no check ran on is checked again first; sending it back would revise nothing.
    unchecked = replace(NOTHING_OPEN, check_run_missing=True)
    assert open_decisions(summary, unchecked, blocked=True).next_step is NextStep.CHECK


def test_a_question_without_an_expected_answer_is_counted_as_a_question_not_a_finding() -> None:
    """#241: a change that brings only a new question read "1 finding needs your confirmation"."""
    module = _item(ProjectItemKind.COMPETENCY_QUESTION)
    summary = review_summary([module], [], HEAD, ADA, frozenset({module}))
    findings = OpenFindings(
        check_run_missing=False,
        failing_check_ids=(),
        not_runnable_check_ids=(),
        conflict_check_missing=False,
        conflict_finding_count=0,
        unchecked_question_ids=("question@a",),
    )

    decisions = open_decisions(summary, findings, blocked=False)

    assert (decisions.confirmation, decisions.next_step) == (True, NextStep.CONFIRM)
    assert (decisions.covered_findings, decisions.covered_questions) == (0, 1)
