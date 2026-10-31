"""Spec: ADR-0026-D2 and Q6, a curators' review step (`review_change_set`). Approvals leave
the step waiting for the other curators; a merge settles it and the merge step becomes due;
a send-back makes the proposing step due again, on request; a scrap ends the run's way
forward. Pure, over synthetic logs; fictional IDs."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import Final

from dmw.content.public.process import OutputPartName, StepStart
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetEvent
from dmw.kernel.ids import ChangeSetId, TurnId, UserId
from dmw.threads.domain.entries import SYSTEM_AUTHOR, OutcomeNoticePayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS, WorkflowOutline
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import NoDecision, RequestAgentTurn, decide
from dmw.threads.domain.turn_entries import ChangeSetResult
from tests.threads.log_builder import OUTLINE, WORKFLOW, LogBuilder

_AGENT, _HUMAN, _ = OUTLINE.steps
REVIEW_OUTLINE: Final = WorkflowOutline(
    workflow=WORKFLOW,
    steps=(
        replace(_AGENT, key="propose"),
        replace(_AGENT, key="check"),
        replace(
            _HUMAN,
            key="review",
            input_bindings=MappingProxyType({"change_set": ("propose", OutputPartName.RESULT)}),
        ),
        replace(_AGENT, key="merge", start=StepStart.AUTOMATIC),
    ),
)
CHANGE_SET: Final = ChangeSetResult(
    output_kind="change_set",
    change_set_id=str(ChangeSetId.generate()),
    head="3b18e512dba79e4c8300dd08aeb37f8e728b8dad",
)
SECOND_CURATOR: Final = UserId.generate()


def _waiting_review() -> tuple[LogBuilder, int]:
    """Proposed and checked; the curators' review waits."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    for key in ("propose", "check"):
        turn = TurnId.generate()
        log.finished(turn, log.requested(turn, step_key=key))
    return log, log.change_set_review("review", CHANGE_SET)


def _states(log: LogBuilder) -> dict[str, StepProgressState]:
    view = fold_path(log.entries, REVIEW_OUTLINE, first_own_number=1)
    return {key: progress.state for key, progress in view.step_progress.items()}


def test_an_approval_leaves_the_review_waiting_and_a_merge_makes_the_merge_step_due() -> None:
    log, request = _waiting_review()
    log.curator_answered(request, ReviewDecisionKind.APPROVE, CHANGE_SET)
    view = fold_path(log.entries, REVIEW_OUTLINE, first_own_number=1)
    assert view.open_human_step is not None
    assert view.open_human_step.request_entry == request
    assert _states(log)["review"] is StepProgressState.IN_PROGRESS

    log.curator_answered(request, ReviewDecisionKind.MERGE, CHANGE_SET, by=SECOND_CURATOR)
    view = fold_path(log.entries, REVIEW_OUTLINE, first_own_number=1)
    assert view.open_human_step is None
    assert _states(log)["review"] is StepProgressState.DONE
    assert view.outputs[("review", OutputPartName.CHOICE)].text == "merge"
    assert view.outputs[("review", OutputPartName.RESULT)].structured == CHANGE_SET
    decision = decide(view, REVIEW_OUTLINE, NO_PERSON_INPUTS, serves_participants=False)
    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "merge"


def test_a_send_back_makes_the_proposing_step_due_on_request() -> None:
    log, request = _waiting_review()
    log.curator_answered(
        request, ReviewDecisionKind.REQUEST_CHANGES, CHANGE_SET, send_back_to="propose"
    )
    view = fold_path(log.entries, REVIEW_OUTLINE, first_own_number=1)
    assert _states(log) == {
        "propose": StepProgressState.DUE,
        "check": StepProgressState.NOT_DUE,
        "review": StepProgressState.NOT_DUE,
        "merge": StepProgressState.NOT_DUE,
    }
    assert not view.step_progress["propose"].automatic_eligible
    assert view.open_human_step is None
    assert isinstance(
        decide(view, REVIEW_OUTLINE, NO_PERSON_INPUTS, serves_participants=False), NoDecision
    )


def test_a_scrap_settles_the_review_and_nothing_after_it_runs() -> None:
    log, request = _waiting_review()
    log.curator_answered(request, ReviewDecisionKind.SCRAP, CHANGE_SET)
    view = fold_path(log.entries, REVIEW_OUTLINE, first_own_number=1)
    assert _states(log)["review"] is StepProgressState.DONE
    assert _states(log)["merge"] is StepProgressState.NOT_DUE
    assert isinstance(
        decide(view, REVIEW_OUTLINE, NO_PERSON_INPUTS, serves_participants=False), NoDecision
    )
    assert not view.workflow_completed


def test_the_latest_outcome_notice_is_the_threads_outcome() -> None:
    """ADR-0026-D4: the header shows the latest outcome, apart from completion."""
    log, request = _waiting_review()
    log.curator_answered(
        request, ReviewDecisionKind.REQUEST_CHANGES, CHANGE_SET, send_back_to="propose"
    )
    for outcome in (ChangeSetEvent.SEND_BACK, ChangeSetEvent.MERGE):
        log.entries.append(
            log.entries[-1].model_copy(
                update={
                    "number": log.entries[-1].number + 1,
                    "author": SYSTEM_AUTHOR,
                    "payload": OutcomeNoticePayload(
                        kind="outcome_notice",
                        change_set_id=CHANGE_SET.change_set_id,
                        outcome=outcome,
                        by=str(SECOND_CURATOR),
                        reason="Fictional reason.",
                    ),
                }
            )
        )
    view = fold_path(log.entries, REVIEW_OUTLINE, first_own_number=1)
    assert view.latest_outcome is not None
    assert view.latest_outcome.outcome is ChangeSetEvent.MERGE
    assert not view.workflow_completed


def test_a_send_back_comment_is_handed_to_the_steps_next_turn_only() -> None:
    """ADR-0026 Q6: the comment is input to the step it was sent back to, whatever its
    session, until that step's next turn is requested."""
    log, request = _waiting_review()
    answer = log.curator_answered(
        request, ReviewDecisionKind.REQUEST_CHANGES, CHANGE_SET, send_back_to="propose"
    )
    view = fold_path(log.entries, REVIEW_OUTLINE, first_own_number=1)
    note = view.sent_back_comments["propose"]
    assert (note.number, note.text) == (answer, "Fictional reason.")
    assert view.uncovered_messages == (), "no reply turn starts by itself"

    log.requested(TurnId.generate(), step_key="propose")
    view = fold_path(log.entries, REVIEW_OUTLINE, first_own_number=1)
    assert "propose" not in view.sent_back_comments
