"""Spec: W-22 landing 3, slice 2 (P3, P8; the map's witnesses X01 and D26): what one person may do
in a Run comes from the same rules its commands' guards raise from, with module A's COMMENT given
as a value. A refused action names why, and module C says whether that is about the person or about
the Run (slice 4, the product lead, 31 Oct)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.kernel.action_decisions import AccessRemedy, PermissionRefusal, RefusalConcern, RemedyGroup
from dmw.kernel.ids import ChangeSetId, TurnId
from dmw.threads.domain.action_rules import ActionRefusal
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.domain.viewer_actions import (
    HostLacking,
    PermissionSource,
    ThreadViewer,
    ViewerAction,
    ViewerActionName,
    ViewerPermissions,
    thread_viewer,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from tests.threads.log_builder import HOST, OTHER, OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.path_types import PathView, WorkflowOutline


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
    )
    return {
        action.action: action.refusal for action in viewer.actions if action.action in _RUN_LEVEL
    }


def _steps(
    log: LogBuilder, actor: UserId, outline: WorkflowOutline = OUTLINE
) -> dict[tuple[ViewerActionName, str | None], ActionRefusal | PermissionRefusal | None]:
    view = fold_path(log.entries, outline, first_own_number=1)
    viewer = thread_viewer(
        view, str(actor), outline, permissions=_WRITES, serves_participants=False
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
        view, str(OTHER), OUTLINE, permissions=permissions, serves_participants=False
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


def _saved_waiting_for_its_host() -> PathView:
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.human_step("review")
    return fold_path(log.entries, OUTLINE, first_own_number=1)


def _actions(
    view: PathView, actor: UserId, permissions: ViewerPermissions
) -> dict[ViewerActionName, ViewerAction]:
    viewer = thread_viewer(
        view, str(actor), OUTLINE, permissions=permissions, serves_participants=False
    )
    return {action.action: action for action in viewer.actions}


def test_only_a_person_who_could_answer_is_told_what_the_runs_workflow_needs_of_them() -> None:
    """Spec: Johannes, 17 Nov 09:07 (IM-DATA-MODEL): only people who may release answer a
    release Run's steps; and the orchestrator's walk on ba58c3c7c, fault 1: whose answer a step
    waits for is said before a missing permission, so a person who isn't asked reads one line,
    and only one who could otherwise answer gets module A's remedy. Writing stays open."""
    remedy = AccessRemedy(needs="release", holders=["Releasers"], deciders=[], can_request=False)
    view = _saved_waiting_for_its_host()
    lacking = replace(_WRITES, may_run=False, run_remedy=remedy)

    asked = _actions(view, HOST, lacking)[ViewerActionName.ANSWER_REQUEST]
    assert asked.refusal is PermissionRefusal.MISSING_PERMISSION
    assert asked.remedy == remedy
    not_asked = _actions(view, OTHER, lacking)[ViewerActionName.ANSWER_REQUEST]
    assert not_asked.refusal is ActionRefusal.SAVED_NOT_HOST
    assert not_asked.remedy is None
    assert _actions(view, HOST, lacking)[ViewerActionName.POST_MESSAGE].refusal is None


def test_a_saved_runs_step_its_host_may_not_answer_tells_others_to_fork_not_to_wait() -> None:
    """Spec: Sol's round on 5beabbda8, P2-4, and the orchestrator, 17 Nov: a saved Run waits for
    its host; one who lacks what its Workflow needs never answers, so a person who may is told
    to fork it, never given the host's PC. Nobody but the host is asked, so nobody else is told
    their own missing permission there."""
    view = _saved_waiting_for_its_host()

    def answering(permissions: ViewerPermissions) -> object:
        return _actions(view, OTHER, permissions)[ViewerActionName.ANSWER_REQUEST].refusal

    host_lacking = replace(_WRITES, host_lacking=HostLacking(None))
    assert answering(host_lacking) is ActionRefusal.HOST_LACKS_PERMISSION
    assert ActionRefusal.HOST_LACKS_PERMISSION.concern is RefusalConcern.STATE
    assert answering(_WRITES) is ActionRefusal.SAVED_NOT_HOST, "a host who may: wait"
    assert answering(replace(host_lacking, may_run=False)) is ActionRefusal.HOST_LACKS_PERMISSION


def test_a_step_its_host_may_not_answer_names_what_the_host_lacks() -> None:
    """Spec: the orchestrator's walk on 710adf694, fault 1: on held-release the step's line named
    neither its host nor the missing permission; module C's refusal carries module A's remedy for
    the host, so the step can say what they lack."""
    remedy = AccessRemedy(needs="release", holders=["Releasers"], deciders=[], can_request=False)
    held = replace(_WRITES, host_lacking=HostLacking(remedy))

    answering = _actions(_saved_waiting_for_its_host(), OTHER, held)[
        ViewerActionName.ANSWER_REQUEST
    ]
    assert answering.refusal is ActionRefusal.HOST_LACKS_PERMISSION
    assert answering.remedy == remedy


_RELEASING = AccessRemedy(needs="release", holders=["Releasers"], deciders=[], can_request=False)
_PROPOSING = AccessRemedy(needs="propose", holders=[], deciders=[], can_request=True)


def _live_hosted() -> PathView:
    log = LogBuilder().started(workflow=True)
    log.attached()
    return fold_path(log.entries, OUTLINE, first_own_number=1)


def test_a_fork_opens_by_the_right_to_propose_and_its_own_plan_decides_the_rest() -> None:
    """Spec: Sol's round on 2912df2bd, P2 1: a fork's admission is its own plan's, which can
    follow another process schema than the Run does now, so the viewer's Fork is the basic
    right only: opening the fork, at any entry, needs PROPOSE_CHANGE, and the fork preview
    decides the chosen fork by what its own process schema needs."""
    view = _live_hosted()
    lacking = replace(_WRITES, may_run=False, run_remedy=_RELEASING)

    assert _actions(view, HOST, lacking)[ViewerActionName.FORK].refusal is None
    not_proposing = replace(lacking, may_propose=False, propose_remedy=_PROPOSING)
    refused = _actions(view, HOST, not_proposing)[ViewerActionName.FORK]
    assert refused.refusal is PermissionRefusal.MISSING_PERMISSION
    assert refused.remedy == _PROPOSING


def test_a_batch_is_offered_to_a_host_who_may_propose_and_do_what_its_workflow_needs() -> None:
    """Spec: the orchestrator's walk on ba58c3c7c, fault 3, and Sol's round on 2912df2bd, P2 4: a
    batch's items start the Run's Workflow, which `RunAdmission` refuses to whoever lacks what it
    needs, through the batch route, which requires PROPOSE_CHANGE; the viewer offers it by both,
    with module A's remedy, so a host who may release but not propose is refused it."""
    view = _live_hosted()

    def batch(permissions: ViewerPermissions) -> ViewerAction:
        return _actions(view, HOST, permissions)[ViewerActionName.RUN_ON_MANY]

    assert batch(_WRITES).refusal is None
    not_running = batch(replace(_WRITES, may_run=False, run_remedy=_RELEASING))
    assert not_running.refusal is PermissionRefusal.MISSING_PERMISSION
    assert not_running.remedy == _RELEASING
    releasing_only = batch(replace(_WRITES, may_propose=False, propose_remedy=_PROPOSING))
    assert releasing_only.refusal is PermissionRefusal.MISSING_PERMISSION
    assert releasing_only.remedy == _PROPOSING


def test_a_lacking_permission_says_whether_the_action_or_the_runs_process_schema_needs_it() -> None:
    """Spec: Sol's round on 2912df2bd, P2 3: where a missing grant comes from is the server's to
    say, never the web's to guess from its name: the action's own right in the project, or what
    the Run's process schema needs of whoever answers or hosts it. Other refusals say neither."""
    view = _saved_waiting_for_its_host()
    lacking = ViewerPermissions(
        may_comment=False, may_propose=False, may_remove=False, may_run=False
    )

    def source(actor: UserId, permissions: ViewerPermissions, action: ViewerActionName) -> object:
        return _actions(view, actor, permissions)[action].permission_source

    assert source(HOST, lacking, ViewerActionName.POST_MESSAGE) is PermissionSource.ACTION
    assert source(HOST, lacking, ViewerActionName.FORK) is PermissionSource.ACTION
    assert source(HOST, lacking, ViewerActionName.REMOVE) is PermissionSource.ACTION
    may_write = replace(lacking, may_comment=True)
    answering = ViewerActionName.ANSWER_REQUEST
    assert source(HOST, may_write, answering) is PermissionSource.PROCESS_SCHEMA
    held = replace(_WRITES, host_lacking=HostLacking(_RELEASING))
    assert source(OTHER, held, answering) is PermissionSource.PROCESS_SCHEMA
    assert source(OTHER, _WRITES, answering) is None, "waiting for a host who may answer"
    assert source(OTHER, _WRITES, ViewerActionName.RENAME) is None, "not the host"


def test_the_host_role_is_offered_only_to_whoever_its_runs_workflow_would_admit() -> None:
    """Spec: the orchestrator on 710adf694: taking the host role passes `RunAdmission` as a
    start does, so the viewer offers asking for it and accepting it by that decision, with
    module A's remedy; a person who may run the Workflow is offered both as before."""
    remedy = AccessRemedy(needs="release", holders=["Releasers"], deciders=[], can_request=False)
    view = fold_path(LogBuilder().started(workflow=True).entries, OUTLINE, first_own_number=1)
    lacking = replace(_WRITES, may_run=False, run_remedy=remedy)

    for action in (ViewerActionName.REQUEST_HOSTING, ViewerActionName.ACCEPT_HOSTING):
        refused = _actions(view, OTHER, lacking)[action]
        assert refused.refusal is PermissionRefusal.MISSING_PERMISSION, action
        assert refused.remedy == remedy
        assert _actions(view, OTHER, _WRITES)[action].refusal is None, action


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
        view, str(OTHER), OUTLINE, permissions=_WRITES, serves_participants=False
    )
    skip = next(a for a in participant.actions if a.action is ViewerActionName.SKIP_STEP)
    assert (skip.refusal, skip.concern) == (ActionRefusal.NOT_HOST, RefusalConcern.VIEWER)

    log.closed()
    closed = fold_path(log.entries, OUTLINE, first_own_number=1)
    hosting = thread_viewer(
        closed, str(HOST), OUTLINE, permissions=_WRITES, serves_participants=False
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
            view, str(OTHER), OUTLINE, permissions=permissions, serves_participants=False
        )
        decided = {a.action: a.refusal for a in viewer.actions}
        assert decided[ViewerActionName.FORK] is refusal
        assert decided[ViewerActionName.SAVE_AS_WORKFLOW] is refusal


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
        view, str(actor), OUTLINE, permissions=permissions, serves_participants=False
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
