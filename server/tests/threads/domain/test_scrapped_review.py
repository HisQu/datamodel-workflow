"""Spec: a scrap ends the Run's way forward (ADR-0026: "a scrap ends the run's way forward"),
whichever path scrapped the change set. A change set scrapped before its Run asked for its
review (on the review page while an earlier step still ran) ends that review step as soon as
it is asked: the Run waits for no answer nobody can give (3 Dec, the import Run that stayed
listed as waiting)."""

from __future__ import annotations

from dmw.content.public.versioning import ChangeSetEvent
from dmw.kernel.ids import ChangeSetId, TurnId
from dmw.threads.domain.entries import OutcomeNoticePayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS, WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.thread_status import (
    ThreadDisplayStatus,
    display_status,
    folded_status,
    folded_steps,
)
from dmw.threads.domain.turn_entries import ChangeSetResult
from tests.threads.log_builder import OTHER, OUTLINE, LogBuilder

REVIEWED = ChangeSetId.generate()


def _change_set(change_set: ChangeSetId) -> ChangeSetResult:
    return ChangeSetResult(output_kind="change_set", change_set_id=str(change_set), head="a" * 40)


def _scrap_noticed(log: LogBuilder, change_set: ChangeSetId) -> None:
    log.appended(
        OutcomeNoticePayload(
            kind="outcome_notice",
            change_set_id=str(change_set),
            outcome=ChangeSetEvent.SCRAP,
            by=str(OTHER),
            reason="A fictional reason.",
            merged_head=None,
        ),
        by_system=True,
    )


def _proposed(change_set: ChangeSetId) -> LogBuilder:
    """A Run whose first step proposed `change_set`: its review step is due."""
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    request = log.requested(turn, step_key=OUTLINE.steps[0].key)
    log.finished(turn, request, output_entry=log.step_output(turn, _change_set(change_set)))
    return log


def _status(log: LogBuilder, outline: WorkflowOutline) -> ThreadDisplayStatus:
    view = fold_path(log.entries, outline, first_own_number=1)
    steps = folded_steps(view, outline, NO_PERSON_INPUTS)
    return display_status(folded_status(view, steps, outline), open_turn_state=None, waits=())


def test_a_review_asked_for_a_change_set_already_scrapped_ends_at_once() -> None:
    log = _proposed(REVIEWED)
    _scrap_noticed(log, REVIEWED)
    log.change_set_review(OUTLINE.steps[1].key, _change_set(REVIEWED))

    view = fold_path(log.entries, OUTLINE, first_own_number=1)

    assert view.open_human_step is None
    assert view.step_progress[OUTLINE.steps[1].key].state is StepProgressState.DONE
    # The way forward ends here: no later step becomes due (as a scrap answered in the Run).
    assert view.step_progress[OUTLINE.steps[2].key].state is StepProgressState.NOT_DUE
    assert _status(log, OUTLINE) is not ThreadDisplayStatus.INPUT


def test_a_scrap_of_another_change_set_leaves_the_review_waiting() -> None:
    log = _proposed(REVIEWED)
    _scrap_noticed(log, ChangeSetId.generate())
    log.change_set_review(OUTLINE.steps[1].key, _change_set(REVIEWED))

    view = fold_path(log.entries, OUTLINE, first_own_number=1)

    assert view.open_human_step is not None
    assert _status(log, OUTLINE) is ThreadDisplayStatus.INPUT
