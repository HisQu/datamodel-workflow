"""Spec: Johannes, 17 Nov 09:07 (IM-DATA-MODEL: "only people who may release may start and answer
a release Run"), and the orchestrator's walks and Sol's rounds on the release screen: what the
Run's process schema needs (`RunAdmission`) decides, in the viewer, who answers its steps, who
forks it and where, who runs a batch of it and who takes its host role, each with module A's
remedy and whose need it is."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.public.process import NOTHING_NEEDED
from dmw.kernel.action_decisions import AccessRemedy, PermissionRefusal, RefusalConcern
from dmw.kernel.ids import TurnId
from dmw.threads.domain.action_rules import ActionRefusal
from dmw.threads.domain.fork_admission import PermissionSource
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.viewer_actions import (
    HostLacking,
    ViewerAction,
    ViewerActionName,
    ViewerPermissions,
    thread_viewer,
)
from tests.threads.domain.test_viewer_actions import _WRITES
from tests.threads.log_builder import HOST, OTHER, OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.path_types import PathView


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
        view,
        str(actor),
        OUTLINE,
        permissions=permissions,
        serves_participants=False,
        needed_steps=NOTHING_NEEDED,
        offers_a_save=True,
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


def test_a_fork_at_the_latest_entry_is_decided_by_what_the_runs_process_schema_needs_now() -> None:
    """Spec: the orchestrator's walk on d0763d1ea, fault 3: on Bruno's release Run Konrad was led
    by a primary Fork and a fork card to a fork the server refuses him. A fork at the latest
    entry follows the Run's process schema now, so module C decides it by that, with module A's
    remedy and its source, and the web keeps Fork without offering it as the way on."""
    view = _live_hosted()
    latest = ViewerActionName.FORK_AT_LATEST

    assert _actions(view, OTHER, _WRITES)[latest].refusal is None
    refused = _actions(view, OTHER, replace(_WRITES, may_run=False, run_remedy=_RELEASING))[latest]
    assert refused.refusal is PermissionRefusal.MISSING_PERMISSION
    assert (refused.remedy, refused.permission_source) == (
        _RELEASING,
        PermissionSource.PROCESS_SCHEMA,
    )
    reader = replace(_WRITES, may_propose=False, may_run=False, propose_remedy=_PROPOSING)
    assert _actions(view, OTHER, reader)[latest].permission_source is PermissionSource.ACTION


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
