"""Spec: W-22 landing 3, slice 2 (P3, P8; the map's witnesses X01 and D26): what one person may do
in a Run comes from the same rules its commands' guards raise from, with module A's COMMENT given
as a value. A refused action names why, and module C says whether that is about the person or about
the Run (slice 4, the product lead, 31 Oct)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.kernel.ids import ChangeSetId, TurnId
from dmw.threads.domain.action_rules import ActionRefusal, RefusalConcern
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.domain.viewer_actions import ThreadViewer, ViewerActionName, thread_viewer
from tests.threads.log_builder import HOST, OTHER, OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.path_types import WorkflowOutline


_RUN_LEVEL = frozenset(
    {
        ViewerActionName.POST_MESSAGE,
        ViewerActionName.REQUEST_REPLY,
        ViewerActionName.CANCEL_TURN,
        ViewerActionName.ANSWER_REQUEST,
    }
)


def _viewer(
    log: LogBuilder, actor: UserId, *, may_comment: bool = True, serves_participants: bool = False
) -> dict[ViewerActionName, ActionRefusal | None]:
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    viewer: ThreadViewer = thread_viewer(
        view, str(actor), OUTLINE, may_comment=may_comment, serves_participants=serves_participants
    )
    return {
        action.action: action.refusal for action in viewer.actions if action.action in _RUN_LEVEL
    }


def _steps(
    log: LogBuilder, actor: UserId, outline: WorkflowOutline = OUTLINE
) -> dict[tuple[ViewerActionName, str | None], ActionRefusal | None]:
    view = fold_path(log.entries, outline, first_own_number=1)
    viewer = thread_viewer(view, str(actor), outline, may_comment=True, serves_participants=False)
    return {(action.action, action.target): action.refusal for action in viewer.actions}


def _live_with_open_turn() -> LogBuilder:
    log = LogBuilder().started(workflow=True)
    log.attached()
    log.requested(TurnId.generate(), step_key="annotate")
    return log


def test_a_reader_without_comment_is_offered_no_writing_x01() -> None:
    actions = _viewer(_live_with_open_turn(), OTHER, may_comment=False)

    assert actions[ViewerActionName.POST_MESSAGE] is ActionRefusal.NO_COMMENT_PERMISSION
    assert actions[ViewerActionName.CANCEL_TURN] is ActionRefusal.NO_COMMENT_PERMISSION


def test_a_live_participant_writes_but_runs_the_agent_only_on_their_own_route() -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()

    participant = _viewer(log, OTHER)
    served = _viewer(log, OTHER, serves_participants=True)

    assert participant[ViewerActionName.POST_MESSAGE] is None
    assert participant[ViewerActionName.REQUEST_REPLY] is ActionRefusal.NOT_OWN_ROUTE
    assert served[ViewerActionName.REQUEST_REPLY] is None


def test_in_a_saved_run_only_the_host_cancels_the_turn_it_can_see_d26() -> None:
    log = LogBuilder().started(workflow=True)
    log.requested(TurnId.generate(), step_key="annotate")

    assert _viewer(log, OTHER)[ViewerActionName.CANCEL_TURN] is ActionRefusal.SAVED_NOT_HOST
    assert _viewer(log, HOST)[ViewerActionName.CANCEL_TURN] is None


def test_a_saved_runs_request_is_its_hosts_and_a_review_its_curators_whoever_hosts() -> None:
    asking = LogBuilder().started(workflow=True)
    reviewing = LogBuilder().started(workflow=True)
    for log in (asking, reviewing):
        turn = TurnId.generate()
        log.finished(turn, log.requested(turn, step_key="annotate"))
    asking.human_step("review")
    reviewing.change_set_review(
        "review",
        ChangeSetResult(
            output_kind="change_set", change_set_id=str(ChangeSetId.generate()), head="a" * 40
        ),
    )

    assert _viewer(asking, OTHER)[ViewerActionName.ANSWER_REQUEST] is ActionRefusal.SAVED_NOT_HOST
    assert _viewer(asking, HOST)[ViewerActionName.ANSWER_REQUEST] is None
    assert _viewer(reviewing, OTHER)[ViewerActionName.ANSWER_REQUEST] is None, (
        "its curators' own rules decide"
    )


def test_a_closed_run_refuses_every_write() -> None:
    log = LogBuilder().started(workflow=True)
    log.closed()

    actions = _viewer(log, HOST)

    assert actions[ViewerActionName.POST_MESSAGE] is ActionRefusal.CLOSED
    assert actions[ViewerActionName.REQUEST_REPLY] is ActionRefusal.CLOSED


def test_a_saved_runs_host_runs_a_built_in_tool_step_without_a_pc_x10() -> None:
    """X10: the server runs a built-in tool, so it needs no route or connector."""
    checking = replace(OUTLINE.steps[2], key="check", kind="tool", runs_on_server=True)
    outline = replace(OUTLINE, steps=(*OUTLINE.steps[:2], checking))
    log = LogBuilder().started(workflow=True)

    actions = _steps(log, HOST, outline)

    assert actions[ViewerActionName.RUN_STEP, "check"] is None
    assert _steps(log, OTHER, outline)[ViewerActionName.RUN_STEP, "check"] is (
        ActionRefusal.SAVED_NOT_HOST
    )


def test_only_the_host_skips_and_runs_to_and_never_to_a_step_that_ran() -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))

    host, participant = _steps(log, HOST), _steps(log, OTHER)

    assert participant[ViewerActionName.SKIP_STEP, "review"] is ActionRefusal.NOT_HOST
    assert host[ViewerActionName.SKIP_STEP, "review"] is None
    assert host[ViewerActionName.RUN_TO, "propose"] is None
    assert host[ViewerActionName.RUN_TO, "annotate"] is ActionRefusal.STEP_ALREADY_RAN
    assert host[ViewerActionName.SKIP_STEP, "annotate"] is ActionRefusal.STEP_NOT_SKIPPABLE


def test_a_refusal_says_whether_it_is_about_the_person_or_the_run() -> None:
    """Refused for who someone is, an action stays in view with its reason; refused by where the
    Run is (closed, busy, past the step), it isn't offered."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    participant = thread_viewer(
        view, str(OTHER), OUTLINE, may_comment=True, serves_participants=False
    )
    skip = next(a for a in participant.actions if a.action is ViewerActionName.SKIP_STEP)
    assert (skip.refusal, skip.concern) == (ActionRefusal.NOT_HOST, RefusalConcern.VIEWER)

    log.closed()
    closed = fold_path(log.entries, OUTLINE, first_own_number=1)
    hosting = thread_viewer(closed, str(HOST), OUTLINE, may_comment=True, serves_participants=False)
    concerns = {a.concern for a in hosting.actions if a.refusal is ActionRefusal.CLOSED}
    assert concerns == {RefusalConcern.RUN}
    allowed = [a for a in hosting.actions if a.refusal is None]
    assert all(a.concern is None for a in allowed)
