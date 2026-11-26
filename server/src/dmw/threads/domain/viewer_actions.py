"""What one person may do in a Run now (W-22 slice 2, P3/P8): the viewer section of the overview
and of that person's live state, built for each caller and never broadcast. Pure.

Each action is decided by the same rule its command's guard raises from (`action_rules.py`), with
module A's permission given as a value, so an offer and its command never disagree. A permission
the person lacks is A's refusal, `missing_permission`, with A's remedy (SOT-02 slice 3) and
whose need it is (`PermissionSource`). A refused action carries its reason and what the reason is
about: the web keeps one refused for who the person is in view and says why, and leaves out one
the Run's state refuses.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from pydantic import Field, model_validator

from dmw.kernel.action_decisions import ActionDecision, PermissionRefusal
from dmw.threads.domain.action_rules import (
    ActionRefusal,
    answer_refusal,
    closed_refusal,
    hand_off_refusal,
    host_refusal,
    hosting_refusal,
    move_refusal,
    route_refusal,
    run_step_refusal,
    run_to_refusal,
    skip_refusal,
    take_hosting_refusal,
    turn_refusal,
    write_refusal,
)
from dmw.threads.domain.answering import own_messages
from dmw.threads.domain.fork_admission import PermissionSource, fork_refusal
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.public.process import NeededSteps
    from dmw.kernel.action_decisions import AccessRemedy
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.path_types import PathView, WorkflowOutline


class ViewerActionName(StrEnum):
    POST_MESSAGE = "post_message"
    REQUEST_REPLY = "request_reply"
    """Ask the agent again without a new message, as "Try again" and "Try with DMW only" do."""
    CANCEL_TURN = "cancel_turn"
    ANSWER_REQUEST = "answer_request"
    """Answer the person step that waits, by whoever may write; a review's or a memory's owner
    answers through its own view, which decides by its owner's rules."""
    RUN_STEP = "run_step"
    """Run, rerun or try a step again; whether its inputs are ready is its plan's."""
    SKIP_STEP = "skip_step"
    RUN_TO = "run_to"
    """Run the Workflow up to a step (F100)."""
    STOP_RUN_TO = "stop_run_to"
    REOPEN = "reopen"
    OFFER_HOSTING = "offer_hosting"
    """Hand the host role on to another participant."""
    REQUEST_HOSTING = "request_hosting"
    """Ask the host for the role, to run the Run on one's own PC (F55's Take over)."""
    ATTACH = "attach"
    """Run the Run on one of one's own PCs, or change how it runs on the one it runs on."""
    MOVE_HOSTING = "move_hosting"
    """Move a live Run to another of one's own PCs."""
    ACCEPT_HOSTING = "accept_hosting"
    """Accept the host role someone offered: to run it on one's own PC, which needs PROPOSE_CHANGE.
    Which offers are one's own to accept, the offers inbox says."""
    APPROVE_HOSTING = "approve_hosting"
    """Approve a request for one's host role; which requests, the offers inbox says."""
    RENAME = "rename"
    CHANGE_SETTINGS = "change_settings"
    """The Run's settings and bindings: its route, its LLM, the entry it works on."""
    LEAVE_WORKFLOW = "leave_workflow"
    RESUME_WORKFLOW = "resume_workflow"
    SWITCH_WORKFLOW = "switch_workflow"
    """Follow another Workflow from here, or a first one in a Run that follows none (F126)."""
    RUN_ON_MANY = "run_on_many"
    """Start this Run's setup on many documents, on the host's PC (UC-8)."""
    FORK = "fork"
    """Open the fork of the Run at an entry, which needs PROPOSE_CHANGE in its project. Whether a
    given fork may start, its own plan's process schema decides (`RunAdmission`): the fork
    preview serves that decision for the entry and Workflow chosen."""
    FORK_AT_LATEST = "fork_at_latest"
    """Fork the Run at its latest entry, as its header and fork offers do, decided as every fork
    is (`fork_refusal`) with the process schema the Run follows now, which that fork's plan
    keeps. Refused for the process schema, Fork stays (an earlier entry may need nothing) but
    isn't offered as the way on."""
    SAVE_AS_WORKFLOW = "save_as_workflow"
    """Propose a Workflow made from the Run's path; needs PROPOSE_CHANGE in its project."""
    REMOVE = "remove"
    """Remove the Run with everything it wrote, through the erasure of Runs (F158 part 3;
    Johannes, 3 Nov 23:45); by the erasure route's own guard. What keeps the Run, its dry run
    says."""


_FROM_PERMISSIONS: frozenset[object] = frozenset(
    {PermissionRefusal.MISSING_PERMISSION, ActionRefusal.HOST_LACKS_PERMISSION}
)


class ViewerAction(ActionDecision[ViewerActionName, ActionRefusal | PermissionRefusal]):
    """One action of the Run and whether this person may take it now. `target` is the open
    turn's ID, the waiting request's entry number, or a step key."""

    permission_source: PermissionSource | None = None
    """Whose need the lacking permission is, on a refusal for one (`missing_permission`,
    `host_lacks_permission`); `None` on every other."""

    @model_validator(mode="after")
    def _source_with_its_refusal(self) -> ViewerAction:
        if (self.permission_source is not None) != (self.refusal in _FROM_PERMISSIONS):
            message = "a permission refusal, and only one, says whose need it is"
            raise ValueError(message)
        return self


class ThreadViewer(ThreadsModel):
    """What the person reading may do now, by the Run's rules and their project permission."""

    actions: list[ViewerAction] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class HostLacking:
    """The Run's host lacks what its Workflow needs, so while it is saved nobody answers its
    steps; module A's remedy for the host lets a step say what they lack."""

    remedy: AccessRemedy | None

    @classmethod
    def among(
        cls, lacking: Mapping[UserId, AccessRemedy | None], host: UserId
    ) -> HostLacking | None:
        """The host's lack among those who lack what the Workflow needs, with their remedy."""
        return cls(lacking[host]) if host in lacking else None


@dataclass(frozen=True, slots=True)
class ViewerPermissions:
    """Module A's project permissions of the person reading, given as values, and what would
    open each one they lack."""

    may_comment: bool
    """COMMENT: write in the project's Runs, which the message, turn and answer routes require;
    the Workflow actions' route requires reading only."""
    may_propose: bool
    """PROPOSE_CHANGE, which running a Run on one's own PC requires."""
    may_remove: bool
    """Every action the erasure of Runs requires (`RUN_ERASURE_NEEDS`, its route's guard)."""
    comment_remedy: AccessRemedy | None = None
    propose_remedy: AccessRemedy | None = None
    remove_remedy: AccessRemedy | None = None
    may_run: bool = True
    """Every permission the Run's Workflow needs (`WorkflowOutline.needs`), which the answer
    route requires."""
    run_remedy: AccessRemedy | None = None
    host_lacking: HostLacking | None = None
    """Set where the Run's host lacks what its Workflow needs: while saved, only they answer."""

    @property
    def commenting(self) -> _Lacking | None:
        return None if self.may_comment else _Lacking(self.comment_remedy, PermissionSource.ACTION)

    @property
    def proposing(self) -> _Lacking | None:
        return None if self.may_propose else _Lacking(self.propose_remedy, PermissionSource.ACTION)

    @property
    def removing(self) -> _Lacking | None:
        return None if self.may_remove else _Lacking(self.remove_remedy, PermissionSource.ACTION)

    @property
    def running(self) -> _Lacking | None:
        return None if self.may_run else _Lacking(self.run_remedy, PermissionSource.PROCESS_SCHEMA)


@dataclass(frozen=True, slots=True)
class _Lacking:
    """Module A's refusal of a permission the person lacks, with what would open it and whose
    need it is."""

    remedy: AccessRemedy | None
    source: PermissionSource


type _Refusal = ActionRefusal | _Lacking | HostLacking | None


def _forking(permissions: ViewerPermissions) -> _Lacking | None:
    """A fork at the latest entry, whose plan follows the process schema the Run follows now."""
    refused = fork_refusal(permissions.proposing, permissions.running)
    return None if refused is None else _Lacking(refused.refusal.remedy, refused.source)


def _action(
    action: ViewerActionName, refusal: _Refusal, *, target: str | None = None
) -> ViewerAction:
    if isinstance(refusal, _Lacking):
        return ViewerAction(
            action=action,
            target=target,
            refusal=PermissionRefusal.MISSING_PERMISSION,
            remedy=refusal.remedy,
            permission_source=refusal.source,
        )
    if isinstance(refusal, HostLacking):
        return ViewerAction(
            action=action,
            target=target,
            refusal=ActionRefusal.HOST_LACKS_PERMISSION,
            remedy=refusal.remedy,
            permission_source=PermissionSource.PROCESS_SCHEMA,
        )
    return ViewerAction(action=action, target=target, refusal=refusal)


def thread_viewer(  # noqa: PLR0913 - the Run, the person, and the Run's plan by keyword
    view: PathView,
    actor: str,
    outline: WorkflowOutline | None,
    *,
    permissions: ViewerPermissions,
    serves_participants: bool,
    needed_steps: NeededSteps,
) -> ThreadViewer:
    """`needed_steps`: the later inputs only each step's output fills (the Run's plan), which
    refuse its skip."""
    commenting = permissions.commenting

    def written(*refusals: ActionRefusal | None) -> _Refusal:
        return _commented(commenting, *refusals)

    writing = write_refusal(view, actor)
    actions = [
        _action(ViewerActionName.POST_MESSAGE, written(writing)),
        _action(
            ViewerActionName.REQUEST_REPLY,
            # Whose agent runs it outlasts an open turn, so it is the reason shown first.
            written(
                writing,
                route_refusal(view, actor, serves_participants=serves_participants),
                turn_refusal(view),
            ),
            # The reply that failed, where Try again hands this person's messages over again.
            target=_failed_reply_target(view, actor),
        ),
    ]
    if view.open_turn is not None:
        actions.append(
            _action(ViewerActionName.CANCEL_TURN, written(writing), target=view.open_turn.turn_id)
        )
    request = view.open_human_step
    if request is not None:
        actions.append(
            _action(
                ViewerActionName.ANSWER_REQUEST,
                # Whose answer the step waits for comes first: only a person who could answer it
                # is told what the Run's Workflow needs of them, with its remedy.
                commenting
                or _host_lacking(answer_refusal(view, actor, request.response_kind), permissions)
                or permissions.running,
                target=str(request.request_entry),
            )
        )
    actions.extend(
        _step_actions(
            view,
            actor,
            outline,
            commenting=commenting,
            serves_participants=serves_participants,
            needed_steps=needed_steps,
        )
    )
    proposing = permissions.proposing
    actions.extend(_hosting_actions(view, actor, proposing=proposing, running=permissions.running))
    actions += [
        # Opening a fork is the basic right; each fork is decided by its own plan
        # (`fork_refusal`), which its preview serves for the entry chosen.
        _action(ViewerActionName.FORK, proposing),
        _action(ViewerActionName.FORK_AT_LATEST, _forking(permissions)),
        _action(ViewerActionName.SAVE_AS_WORKFLOW, proposing),
        _action(ViewerActionName.REMOVE, permissions.removing),
    ]
    return ThreadViewer(actions=actions)


def _failed_reply_target(view: PathView, actor: str) -> str | None:
    """The request entry of the reply that failed since the last turn, when it covered any of
    `actor`'s messages (A3-3); `None` otherwise."""
    failed = view.failed_reply
    if failed is None or not own_messages(failed.covers, actor):
        return None
    return str(failed.request_entry)


def _host_lacking(
    refusal: ActionRefusal | None, permissions: ViewerPermissions
) -> ActionRefusal | HostLacking | None:
    """A saved Run's step waits for its host; one who lacks what its Workflow needs never
    answers it, so the viewer is told what the host lacks and to fork rather than to wait
    (Sol P2-4)."""
    if refusal is ActionRefusal.SAVED_NOT_HOST and permissions.host_lacking is not None:
        return permissions.host_lacking
    return refusal


def _commented(commenting: _Lacking | None, *refusals: ActionRefusal | None) -> _Refusal:
    """An action its route requires COMMENT for: refused without it, else by its first rule that
    refuses."""
    return commenting or next((refusal for refusal in refusals if refusal is not None), None)


def _step_actions(  # noqa: PLR0913 - the Run, the person, and the Run's plan by keyword
    view: PathView,
    actor: str,
    outline: WorkflowOutline | None,
    *,
    commenting: _Lacking | None,
    serves_participants: bool,
    needed_steps: NeededSteps,
) -> list[ViewerAction]:
    """Each step of the Workflow followed now: run it (the turn route, COMMENT), skip it and
    run to it (the host's Workflow actions); and stop a run to a step."""
    if outline is None or not view.step_progress:
        return []
    hosting = hosting_refusal(view, actor)
    actions: list[ViewerAction] = []
    for step in outline.steps:
        running = run_step_refusal(view, actor, step, serves_participants=serves_participants)
        actions += [
            _action(ViewerActionName.RUN_STEP, _commented(commenting, running), target=step.key),
            _action(
                ViewerActionName.SKIP_STEP,
                hosting or skip_refusal(view, step.key, needed_steps),
                target=step.key,
            ),
            _action(
                ViewerActionName.RUN_TO, hosting or run_to_refusal(view, step.key), target=step.key
            ),
        ]
    if view.run_to is not None:
        actions.append(
            _action(
                ViewerActionName.STOP_RUN_TO,
                hosting or run_to_refusal(view, None),
                target=view.run_to,
            )
        )
    return actions


def _hosting_actions(
    view: PathView, actor: str, *, proposing: _Lacking | None, running: _Lacking | None
) -> list[ViewerAction]:
    """The host's own actions and the way to them (P9): each listed where it applies to the Run
    now, refused by the rule its command raises from; a batch's items start as every Run does,
    by the batch route's PROPOSE_CHANGE and what the Run's Workflow needs."""
    hosting = hosting_refusal(view, actor)
    actions = [
        _action(ViewerActionName.RENAME, hosting),
        _action(ViewerActionName.CHANGE_SETTINGS, hosting),
        _action(ViewerActionName.OFFER_HOSTING, hosting),
        _action(ViewerActionName.ATTACH, hosting or proposing),
        # The permissions outlast an open turn, so they are the reason shown first. A host holds
        # what the Run's Workflow needs, as `RunAdmission` decides at the hand-off.
        _action(ViewerActionName.ACCEPT_HOSTING, proposing or running or hand_off_refusal(view)),
        _action(ViewerActionName.APPROVE_HOSTING, hand_off_refusal(view)),
        _action(
            ViewerActionName.REQUEST_HOSTING,
            take_hosting_refusal(view, actor) or proposing or running,
        ),
        _action(ViewerActionName.SWITCH_WORKFLOW, hosting or turn_refusal(view)),
    ]
    if view.state is ThreadState.LIVE:
        actions.append(
            _action(ViewerActionName.MOVE_HOSTING, hosting or proposing or move_refusal(view))
        )
    if closed_refusal(view) is not None:
        actions.append(_action(ViewerActionName.REOPEN, host_refusal(view, actor)))
    if view.workflow is not None:
        actions.append(_action(ViewerActionName.RUN_ON_MANY, hosting or proposing or running))
        leaving = (
            ViewerActionName.LEAVE_WORKFLOW
            if view.workflow_active
            else ViewerActionName.RESUME_WORKFLOW
        )
        if not view.workflow_completed:
            actions.append(_action(leaving, hosting))
    return actions
