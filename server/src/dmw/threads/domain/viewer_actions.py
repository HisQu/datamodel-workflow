"""What one person may do in a Run now (W-22 slice 2, P3/P8): the viewer section of the overview
and of that person's live state, built for each caller and never broadcast. Pure.

Each action is decided by the same rule its command's guard raises from (`action_rules.py`), with
module A's permission given as a value, so an offer and its command never disagree. A refused
action carries its reason and what the reason is about: the web keeps one refused for who the
person is in view and says why, and leaves out one the Run's state refuses.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from pydantic import Field

from dmw.kernel.action_decisions import ActionDecision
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
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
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
    """Fork the Run at an entry into a new Run of the same project; needs PROPOSE_CHANGE there."""
    SAVE_AS_WORKFLOW = "save_as_workflow"
    """Propose a Workflow made from the Run's path; needs PROPOSE_CHANGE in its project."""


class ViewerAction(ActionDecision[ViewerActionName, ActionRefusal]):
    """One action of the Run and whether this person may take it now. `target` is the open
    turn's ID, the waiting request's entry number, or a step key."""


class ThreadViewer(ThreadsModel):
    """What the person reading may do now, by the Run's rules and their project permission."""

    actions: list[ViewerAction] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ViewerPermissions:
    """Module A's project permissions of the person reading, given as values."""

    may_comment: bool
    """COMMENT: write in the project's Runs, which the message, turn and answer routes require;
    the Workflow actions' route requires reading only."""
    may_propose: bool
    """PROPOSE_CHANGE, which running a Run on one's own PC requires."""


def thread_viewer(
    view: PathView,
    actor: str,
    outline: WorkflowOutline | None,
    *,
    permissions: ViewerPermissions,
    serves_participants: bool,
) -> ThreadViewer:
    may_comment = permissions.may_comment

    def written(*refusals: ActionRefusal | None) -> ActionRefusal | None:
        return _commented(may_comment, *refusals)

    writing = write_refusal(view, actor)
    actions = [
        ViewerAction(action=ViewerActionName.POST_MESSAGE, refusal=written(writing)),
        ViewerAction(
            action=ViewerActionName.REQUEST_REPLY,
            # Whose agent runs it outlasts an open turn, so it is the reason shown first.
            refusal=written(
                writing,
                route_refusal(view, actor, serves_participants=serves_participants),
                turn_refusal(view),
            ),
        ),
    ]
    if view.open_turn is not None:
        actions.append(
            ViewerAction(
                action=ViewerActionName.CANCEL_TURN,
                target=view.open_turn.turn_id,
                refusal=written(writing),
            )
        )
    request = view.open_human_step
    if request is not None:
        actions.append(
            ViewerAction(
                action=ViewerActionName.ANSWER_REQUEST,
                target=str(request.request_entry),
                refusal=written(answer_refusal(view, actor, request.response_kind)),
            )
        )
    actions.extend(
        _step_actions(
            view, actor, outline, may_comment=may_comment, serves_participants=serves_participants
        )
    )
    actions.extend(_hosting_actions(view, actor, may_propose=permissions.may_propose))
    proposing = None if permissions.may_propose else ActionRefusal.NO_PROPOSE_PERMISSION
    actions += [
        ViewerAction(action=ViewerActionName.FORK, refusal=proposing),
        ViewerAction(action=ViewerActionName.SAVE_AS_WORKFLOW, refusal=proposing),
    ]
    return ThreadViewer(actions=actions)


def _commented(may_comment: bool, *refusals: ActionRefusal | None) -> ActionRefusal | None:  # noqa: FBT001
    """An action its route requires COMMENT for: refused without it, else by its first rule that
    refuses."""
    if not may_comment:
        return ActionRefusal.NO_COMMENT_PERMISSION
    return next((refusal for refusal in refusals if refusal is not None), None)


def _step_actions(
    view: PathView,
    actor: str,
    outline: WorkflowOutline | None,
    *,
    may_comment: bool,
    serves_participants: bool,
) -> list[ViewerAction]:
    """Each step of the Workflow followed now: run it (the turn route, COMMENT), skip it and
    run to it (the host's Workflow actions); and stop a run to a step."""
    if outline is None or not view.step_progress:
        return []
    hosting = hosting_refusal(view, actor)
    actions: list[ViewerAction] = []
    for step in outline.steps:
        actions += [
            ViewerAction(
                action=ViewerActionName.RUN_STEP,
                target=step.key,
                refusal=_commented(
                    may_comment,
                    run_step_refusal(view, actor, step, serves_participants=serves_participants),
                ),
            ),
            ViewerAction(
                action=ViewerActionName.SKIP_STEP,
                target=step.key,
                refusal=hosting or skip_refusal(view, step.key),
            ),
            ViewerAction(
                action=ViewerActionName.RUN_TO,
                target=step.key,
                refusal=hosting or run_to_refusal(view, step.key),
            ),
        ]
    if view.run_to is not None:
        actions.append(
            ViewerAction(
                action=ViewerActionName.STOP_RUN_TO,
                target=view.run_to,
                refusal=hosting or run_to_refusal(view, None),
            )
        )
    return actions


def _hosting_actions(view: PathView, actor: str, *, may_propose: bool) -> list[ViewerAction]:
    """The host's own actions and the way to them (P9): each listed where it applies to the Run
    now, refused by the rule its command raises from."""
    hosting = hosting_refusal(view, actor)
    actions = [
        ViewerAction(action=ViewerActionName.RENAME, refusal=hosting),
        ViewerAction(action=ViewerActionName.CHANGE_SETTINGS, refusal=hosting),
        ViewerAction(action=ViewerActionName.OFFER_HOSTING, refusal=hosting),
        ViewerAction(
            action=ViewerActionName.ATTACH,
            refusal=hosting or (None if may_propose else ActionRefusal.NO_PROPOSE_PERMISSION),
        ),
        ViewerAction(
            action=ViewerActionName.ACCEPT_HOSTING,
            # The permission outlasts an open turn, so it is the reason shown first.
            refusal=(None if may_propose else ActionRefusal.NO_PROPOSE_PERMISSION)
            or hand_off_refusal(view),
        ),
        ViewerAction(action=ViewerActionName.APPROVE_HOSTING, refusal=hand_off_refusal(view)),
        ViewerAction(
            action=ViewerActionName.REQUEST_HOSTING,
            refusal=take_hosting_refusal(view, actor, may_propose=may_propose),
        ),
        ViewerAction(
            action=ViewerActionName.SWITCH_WORKFLOW, refusal=hosting or turn_refusal(view)
        ),
    ]
    if view.state is ThreadState.LIVE:
        actions.append(
            ViewerAction(
                action=ViewerActionName.MOVE_HOSTING,
                refusal=hosting
                or (None if may_propose else ActionRefusal.NO_PROPOSE_PERMISSION)
                or move_refusal(view),
            )
        )
    if closed_refusal(view) is not None:
        actions.append(
            ViewerAction(action=ViewerActionName.REOPEN, refusal=host_refusal(view, actor))
        )
    if view.workflow is not None:
        actions.append(ViewerAction(action=ViewerActionName.RUN_ON_MANY, refusal=hosting))
        leaving = (
            ViewerActionName.LEAVE_WORKFLOW
            if view.workflow_active
            else ViewerActionName.RESUME_WORKFLOW
        )
        if not view.workflow_completed:
            actions.append(ViewerAction(action=leaving, refusal=hosting))
    return actions
