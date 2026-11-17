"""Spec: W-22 landing 3, slice 1 (the product lead's brief of 31 Oct): every wait names who can
act. A person step's request is for the one its response kind names, whoever hosts, or else for
whoever may write: the host of a saved Run, anyone in a live one. Leaving the Workflow keeps the
request open (W22-D2, provisional), and the Run says so. The answer path decides by this rule."""

from __future__ import annotations

from dmw.kernel.ids import ChangeSetId, TurnId
from dmw.threads.domain.answering import RequestAudience, request_audience
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.status_projection import ProjectedHumanStep, thread_projection
from dmw.threads.domain.thread_status import folded_status, folded_steps
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from tests.threads.log_builder import OUTLINE, LogBuilder


def _annotated(*, live: bool) -> LogBuilder:
    log = LogBuilder().started(workflow=True)
    if live:
        log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    return log


def _waiting(log: LogBuilder) -> ProjectedHumanStep:
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    folded = folded_status(view, folded_steps(view, OUTLINE, NO_PERSON_INPUTS), OUTLINE)
    projected = thread_projection(
        folded, revision=1, open_turn_state=None, waits=(), open_turn_on_server=False
    )
    assert projected.open_human_step is not None
    return projected.open_human_step


def test_a_saved_runs_request_waits_for_its_host_and_a_live_ones_for_anyone_who_writes() -> None:
    saved, live = _annotated(live=False), _annotated(live=True)
    saved.human_step("review")
    live.human_step("review")

    assert _waiting(saved).audience is RequestAudience.HOST
    assert _waiting(live).audience is RequestAudience.PARTICIPANTS


def test_a_review_waits_for_its_curators_whoever_hosts() -> None:
    log = _annotated(live=False)
    log.change_set_review(
        "review",
        ChangeSetResult(
            output_kind="change_set", change_set_id=str(ChangeSetId.generate()), head="a" * 40
        ),
    )

    waiting = _waiting(log)

    assert (waiting.response_kind, waiting.audience) == (
        "review_change_set",
        RequestAudience.CHANGE_SET_CURATORS,
    )


def test_a_request_still_waits_after_the_run_left_its_workflow_and_says_so() -> None:
    log = _annotated(live=True)
    log.human_step("review")
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event", event=WorkflowEventKind.LEFT, step_key=None, workflow=None
        )
    )

    waiting = _waiting(log)

    assert (waiting.workflow_left, waiting.audience) == (True, RequestAudience.PARTICIPANTS)


def test_the_kinds_an_owner_decides_are_never_answered_by_writing() -> None:
    """The answer path picks the writer check or the owner's own rules by this one decision."""
    for kind, owner in (
        ("review_change_set", RequestAudience.CHANGE_SET_CURATORS),
        ("decide_results", RequestAudience.RESULT_CURATORS),
        ("review_memory", RequestAudience.MEMORY_OWNER),
    ):
        for state in (ThreadState.SAVED, ThreadState.LIVE):
            audience = request_audience(kind, state)
            assert (audience, audience.writes) == (owner, False)
    for kind in ("text", "choice", "review_output", "propose_change", "keep_memory"):
        assert request_audience(kind, ThreadState.SAVED).writes
        assert request_audience(kind, ThreadState.LIVE).writes
