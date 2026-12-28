"""Spec: W-22 landing 3, slice 2 (P3, P8; the map's witnesses X01 and D26): what one person may do
in a Run comes from the same rules its commands' guards raise from, with module A's COMMENT given
as a value. A refused action names why, and module C says whether that is about the person or about
the Run (slice 4, the product lead, 31 Oct)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.public.process import NOTHING_NEEDED
from dmw.kernel.action_decisions import AccessRemedy, PermissionRefusal, RefusalConcern, RemedyGroup
from dmw.kernel.ids import ChangeSetId, TurnId
from dmw.threads.domain.action_rules import ActionRefusal
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.domain.viewer_actions import (
    ThreadViewer,
    ViewerActionName,
    ViewerPermissions,
    thread_viewer,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.protocol.turns import TurnOutcome
from tests.threads.log_builder import HOST, OTHER, OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.content.public.process import NeededSteps
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.path_types import WorkflowOutline


_WRITES = ViewerPermissions(may_comment=True, may_propose=True, may_remove=False)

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
) -> dict[ViewerActionName, ActionRefusal | PermissionRefusal | None]:
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    viewer: ThreadViewer = thread_viewer(
        view,
        str(actor),
        OUTLINE,
        permissions=ViewerPermissions(may_comment=may_comment, may_propose=True, may_remove=False),
        serves_participants=serves_participants,
        needed_steps=NOTHING_NEEDED,
        offers_a_save=True,
    )
    return {
        action.action: action.refusal for action in viewer.actions if action.action in _RUN_LEVEL
    }


def _steps(
    log: LogBuilder,
    actor: UserId,
    outline: WorkflowOutline = OUTLINE,
    needed: NeededSteps = NOTHING_NEEDED,
) -> dict[tuple[ViewerActionName, str | None], ActionRefusal | PermissionRefusal | None]:
    view = fold_path(log.entries, outline, first_own_number=1)
    viewer = thread_viewer(
        view,
        str(actor),
        outline,
        permissions=_WRITES,
        serves_participants=False,
        needed_steps=needed,
        offers_a_save=True,
    )
    return {(action.action, action.target): action.refusal for action in viewer.actions}


def _live_with_open_turn() -> LogBuilder:
    log = LogBuilder().started(workflow=True)
    log.attached()
    log.requested(TurnId.generate(), step_key="annotate")
    return log


def test_a_reader_without_comment_is_offered_no_writing_x01() -> None:
    actions = _viewer(_live_with_open_turn(), OTHER, may_comment=False)

    assert actions[ViewerActionName.POST_MESSAGE] is PermissionRefusal.MISSING_PERMISSION
    assert actions[ViewerActionName.CANCEL_TURN] is PermissionRefusal.MISSING_PERMISSION


def test_a_missing_permission_carries_what_module_a_says_would_open_it() -> None:
    """Spec: GS-8 and SOT-02 slice 3. A permission the reader lacks is module A's one refusal,
    `missing_permission`, about the viewer, with A's remedy; the Run's own refusals carry none."""
    remedy = AccessRemedy(
        needs="view",
        holders=["Contributors"],
        holder_groups=[RemedyGroup(name="Contributors", system="contributors")],
        deciders=["Ada Fictional"],
        can_request=True,
    )
    view = fold_path(_live_with_open_turn().entries, OUTLINE, first_own_number=1)
    permissions = ViewerPermissions(
        may_comment=False, may_propose=True, may_remove=False, comment_remedy=remedy
    )
    viewer = thread_viewer(
        view,
        str(OTHER),
        OUTLINE,
        permissions=permissions,
        serves_participants=False,
        needed_steps=NOTHING_NEEDED,
        offers_a_save=True,
    )
    actions = {action.action: action for action in viewer.actions}

    posting = actions[ViewerActionName.POST_MESSAGE]
    assert posting.refusal is PermissionRefusal.MISSING_PERMISSION
    assert posting.concern is RefusalConcern.VIEWER
    assert posting.remedy == remedy
    assert actions[ViewerActionName.RENAME].refusal is ActionRefusal.NOT_HOST
    assert actions[ViewerActionName.RENAME].remedy is None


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


def test_a_step_a_later_step_needs_is_not_offered_for_skipping() -> None:
    """Johannes, 13 Nov 20:12: "How can we guarantee inputs that previous steps deliver
    otherwise". Skip is offered only where nothing later requires the step's output; the
    refusal is about the Run, so the screen leaves Skip out (ADR-0047, D1)."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    needed = {"review": frozenset({"propose.feedback"})}

    assert _steps(log, HOST, needed=needed)[ViewerActionName.SKIP_STEP, "review"] is (
        ActionRefusal.STEP_OUTPUT_NEEDED
    )
    assert ActionRefusal.STEP_OUTPUT_NEEDED.concern is RefusalConcern.STATE
    log.human_step("review")
    assert _steps(log, HOST, needed=needed)[ViewerActionName.SKIP_STEP, "review"] is (
        ActionRefusal.STEP_OUTPUT_NEEDED
    )


def test_a_needed_step_that_failed_is_offered_for_skipping_until_its_result_can_be_given() -> None:
    """The orchestrator, 19 Nov 15:49: until "Give its result yourself" (D2) exists, Skip stays
    the way past a failed step, needed or not; the later step then asks a person for its
    input."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"), outcome=TurnOutcome.FAILED)
    needed = {"annotate": frozenset({"propose.annotations"})}

    assert _steps(log, HOST, needed=needed)[ViewerActionName.SKIP_STEP, "annotate"] is None


def test_a_refusal_says_whether_it_is_about_the_person_or_the_run() -> None:
    """Refused for who someone is, an action stays in view with its reason; refused by where the
    Run is (closed, busy, past the step), it isn't offered."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    participant = thread_viewer(
        view,
        str(OTHER),
        OUTLINE,
        permissions=_WRITES,
        serves_participants=False,
        needed_steps=NOTHING_NEEDED,
        offers_a_save=True,
    )
    skip = next(a for a in participant.actions if a.action is ViewerActionName.SKIP_STEP)
    assert (skip.refusal, skip.concern) == (ActionRefusal.NOT_HOST, RefusalConcern.VIEWER)

    log.closed()
    closed = fold_path(log.entries, OUTLINE, first_own_number=1)
    hosting = thread_viewer(
        closed,
        str(HOST),
        OUTLINE,
        permissions=_WRITES,
        serves_participants=False,
        needed_steps=NOTHING_NEEDED,
        offers_a_save=True,
    )
    concerns = {a.concern for a in hosting.actions if a.refusal is ActionRefusal.CLOSED}
    assert concerns == {RefusalConcern.STATE}
    allowed = [a for a in hosting.actions if a.refusal is None]
    assert all(a.concern is None and a.allowed for a in allowed)
    assert not any(a.allowed for a in hosting.actions if a.refusal is not None)


def test_fork_and_save_as_workflow_need_propose_change_in_the_runs_own_project() -> None:
    """SOT-02 slice 2: both routes require PROPOSE_CHANGE in the Run's project, in any state of
    the Run (a closed Run is forked to go on), so the viewer section decides them by it and the
    web stops judging them by the project chosen in the top bar."""
    log = LogBuilder().started(workflow=True)
    log.closed()
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    for may_propose, refusal in ((True, None), (False, PermissionRefusal.MISSING_PERMISSION)):
        permissions = ViewerPermissions(may_comment=True, may_propose=may_propose, may_remove=False)
        viewer = thread_viewer(
            view,
            str(OTHER),
            OUTLINE,
            permissions=permissions,
            serves_participants=False,
            needed_steps=NOTHING_NEEDED,
            offers_a_save=True,
        )
        decided = {a.action: a.refusal for a in viewer.actions}
        assert decided[ViewerActionName.FORK] is refusal
        assert decided[ViewerActionName.SAVE_AS_WORKFLOW] is refusal


def test_a_run_with_nothing_to_save_does_not_offer_the_save() -> None:
    """Spec: reviews.md R-8 with this section's own rule: an offer and its command never
    disagree. The save refuses every entry of such a Run, a fact of the Run's state, which the
    web leaves out; a person who may not propose is still told of that first."""
    log = LogBuilder().started(workflow=True)
    decided = {}
    for may_propose in (True, False):
        viewer = thread_viewer(
            fold_path(log.entries, OUTLINE, first_own_number=1),
            str(HOST),
            OUTLINE,
            permissions=replace(_WRITES, may_propose=may_propose),
            serves_participants=False,
            needed_steps=NOTHING_NEEDED,
            offers_a_save=False,
        )
        (save,) = (a for a in viewer.actions if a.action is ViewerActionName.SAVE_AS_WORKFLOW)
        decided[may_propose] = (save.refusal, save.concern)

    assert decided[True] == (ActionRefusal.NOTHING_TO_SAVE, RefusalConcern.STATE)
    assert decided[False][0] is PermissionRefusal.MISSING_PERMISSION


_HOSTING = frozenset(
    {
        ViewerActionName.REOPEN,
        ViewerActionName.OFFER_HOSTING,
        ViewerActionName.REQUEST_HOSTING,
        ViewerActionName.ATTACH,
        ViewerActionName.RENAME,
        ViewerActionName.CHANGE_SETTINGS,
        ViewerActionName.LEAVE_WORKFLOW,
        ViewerActionName.RESUME_WORKFLOW,
        ViewerActionName.SWITCH_WORKFLOW,
        ViewerActionName.RUN_ON_MANY,
        ViewerActionName.MOVE_HOSTING,
        ViewerActionName.ACCEPT_HOSTING,
        ViewerActionName.APPROVE_HOSTING,
    }
)


def _hosting(
    log: LogBuilder, actor: UserId, *, may_propose: bool = True
) -> dict[ViewerActionName, ActionRefusal | PermissionRefusal | None]:
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    permissions = ViewerPermissions(may_comment=True, may_propose=may_propose, may_remove=False)
    viewer = thread_viewer(
        view,
        str(actor),
        OUTLINE,
        permissions=permissions,
        serves_participants=False,
        needed_steps=NOTHING_NEEDED,
        offers_a_save=True,
    )
    return {a.action: a.refusal for a in viewer.actions if a.action in _HOSTING}


def test_the_host_runs_their_run_and_others_ask_for_it_p9() -> None:
    """Slice 4 (P9): rename, settings, handing on and the Workflow are the host's; anyone else
    who may propose changes asks for the role (Take over), which the host has already."""
    log = LogBuilder().started(workflow=True)
    log.attached()

    host, participant = _hosting(log, HOST), _hosting(log, OTHER)
    reader = _hosting(log, OTHER, may_propose=False)

    for action in (
        ViewerActionName.RENAME,
        ViewerActionName.CHANGE_SETTINGS,
        ViewerActionName.OFFER_HOSTING,
        ViewerActionName.ATTACH,
        ViewerActionName.SWITCH_WORKFLOW,
        ViewerActionName.LEAVE_WORKFLOW,
        ViewerActionName.RUN_ON_MANY,
    ):
        assert host[action] is None, action
        assert participant[action] is ActionRefusal.NOT_HOST, action
    assert ViewerActionName.RESUME_WORKFLOW not in host, "the Workflow wasn't left"
    assert ViewerActionName.REOPEN not in host, "the Run isn't closed"
    assert host[ViewerActionName.REQUEST_HOSTING] is ActionRefusal.ALREADY_HOST
    assert participant[ViewerActionName.REQUEST_HOSTING] is None
    assert reader[ViewerActionName.REQUEST_HOSTING] is PermissionRefusal.MISSING_PERMISSION


def test_a_left_workflow_is_resumed_and_a_closed_run_only_reopened_by_its_host() -> None:
    log = LogBuilder().started(workflow=True)
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event", event=WorkflowEventKind.LEFT, step_key=None, workflow=None
        )
    )
    left = _hosting(log, HOST)
    assert left[ViewerActionName.RESUME_WORKFLOW] is None
    assert ViewerActionName.LEAVE_WORKFLOW not in left

    log.closed()
    host, participant = _hosting(log, HOST), _hosting(log, OTHER)
    assert host[ViewerActionName.REOPEN] is None
    assert participant[ViewerActionName.REOPEN] is ActionRefusal.NOT_HOST
    assert host[ViewerActionName.RENAME] is ActionRefusal.CLOSED
    assert host[ViewerActionName.REQUEST_HOSTING] is ActionRefusal.CLOSED


def test_a_running_turn_holds_the_run_on_its_pc_and_the_role_with_its_host() -> None:
    """Sol r1 on slice 4: the move to another PC and the role changing hands wait for an open
    turn, as `_require_attachable` and `_hand_off` refuse them; settings on the PC it runs on
    still change."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    idle = _hosting(log, HOST)
    assert idle[ViewerActionName.MOVE_HOSTING] is None
    assert idle[ViewerActionName.ACCEPT_HOSTING] is None
    assert idle[ViewerActionName.APPROVE_HOSTING] is None
    reader = _hosting(log, OTHER, may_propose=False)
    assert reader[ViewerActionName.ACCEPT_HOSTING] is PermissionRefusal.MISSING_PERMISSION, (
        "hosting runs it on their PC (Sol r2 S4)"
    )

    turn = TurnId.generate()
    log.requested(turn, step_key="annotate")
    busy = _hosting(log, HOST)
    assert busy[ViewerActionName.MOVE_HOSTING] is ActionRefusal.TURN_OPEN
    assert busy[ViewerActionName.ACCEPT_HOSTING] is ActionRefusal.TURN_OPEN
    assert busy[ViewerActionName.APPROVE_HOSTING] is ActionRefusal.TURN_OPEN
    assert busy[ViewerActionName.ATTACH] is None, "its settings on the same PC"
    assert ViewerActionName.MOVE_HOSTING not in _hosting(
        LogBuilder().started(workflow=True), HOST
    ), "a saved Run goes live, it doesn't move"
