"""Module C's rules about who may act when in a Run (threads.md T-8), as pure decisions that name
their reason (W-22 slice 2). The command guards (`services/thread_log/guards.py`) raise from them
and the viewer section offers actions by them, so an offer and its command never disagree.

Project permissions are module A's: the API checks them before a command, and the viewer section
gets them as values.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.threads.domain.answering import request_audience, runs_for
from dmw.threads.domain.lifecycles import (
    STEP_PROGRESS_STATE_MACHINE,
    StepProgressEvent,
    StepProgressState,
    ThreadState,
)

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import OutlineStep, PathView


class RefusalConcern(StrEnum):
    """What a refusal is about, so the web knows whether to offer the action at all."""

    VIEWER = "viewer"
    """Who the person is: the action stays in view where it belongs, unavailable, with its
    reason, and where it can be done."""
    RUN = "run"
    """Where the Run is now: the action isn't offered."""


class ActionRefusal(StrEnum):
    """Why an action is not open to a person now; the web says it, and where it can be done."""

    CLOSED = "closed"
    """The Run is closed: fork it to go on."""
    SAVED_NOT_HOST = "saved_not_host"
    """The Run is saved: only its host writes until it is live again."""
    NOT_HOST = "not_host"
    """Only the Run's host does this."""
    NOT_OWN_ROUTE = "not_own_route"
    """Agent turns run on their requester's own agent: take over hosting to run this."""
    TURN_OPEN = "turn_open"
    """An agent turn is open: wait for it or cancel it."""
    REQUEST_WAITING = "request_waiting"
    """A person step waits for its answer: answer it first."""
    NO_COMMENT_PERMISSION = "no_comment_permission"
    """Module A: the person may read the project but not write in its Runs."""
    NO_PROPOSE_PERMISSION = "no_propose_permission"
    """Module A: the person may not propose changes in the project, which running a Run on
    their PC needs."""
    ALREADY_HOST = "already_host"
    """The person hosts the Run already."""
    NO_ACTIVE_WORKFLOW = "no_active_workflow"
    """The Run follows no Workflow now, or left it."""
    STEP_NOT_SKIPPABLE = "step_not_skippable"
    """The step is done, skipped already, or running: only a waiting person step is skipped
    while in progress."""
    STEP_ALREADY_RAN = "step_already_ran"
    """The Workflow runs only to a step that has not run yet."""

    @property
    def concern(self) -> RefusalConcern:
        return RefusalConcern.VIEWER if self in _ABOUT_THE_VIEWER else RefusalConcern.RUN


_ABOUT_THE_VIEWER: Final = frozenset(
    {
        ActionRefusal.SAVED_NOT_HOST,
        ActionRefusal.NOT_HOST,
        ActionRefusal.NOT_OWN_ROUTE,
        ActionRefusal.NO_COMMENT_PERMISSION,
        ActionRefusal.NO_PROPOSE_PERMISSION,
    }
)
"""The refusals someone else may not meet: the host, a person with the permission, on their own
route. The rest are the Run's: closed, busy, or past the step."""


def write_refusal(view: PathView, actor: str) -> ActionRefusal | None:
    """While saved, only the host appends; others read and fork. Closed is read-only."""
    if view.state is ThreadState.CLOSED:
        return ActionRefusal.CLOSED
    if view.state is ThreadState.SAVED and actor != view.host:
        return ActionRefusal.SAVED_NOT_HOST
    return None


def answer_refusal(view: PathView, actor: str, response_kind: str) -> ActionRefusal | None:
    """A request whose kind names its owner is answered by that owner, whoever hosts, until the
    Run closes (its own rules decide who that is); any other by whoever may write."""
    if request_audience(response_kind, view.state).writes:
        return write_refusal(view, actor)
    return ActionRefusal.CLOSED if view.state is ThreadState.CLOSED else None


def host_refusal(view: PathView, actor: str) -> ActionRefusal | None:
    return None if actor == view.host else ActionRefusal.NOT_HOST


def closed_refusal(view: PathView) -> ActionRefusal | None:
    return ActionRefusal.CLOSED if view.state is ThreadState.CLOSED else None


def hosting_refusal(view: PathView, actor: str) -> ActionRefusal | None:
    """The host's own actions on an open Run (the Workflow's, rename, settings, handing it on):
    the host and a writer, as the commands require; the host writes unless the Run is closed."""
    return closed_refusal(view) or host_refusal(view, actor)


def move_refusal(view: PathView) -> ActionRefusal | None:
    """A live Run moves to another PC only while no turn is open on the one it leaves
    (`thread_control._require_attachable`); its settings on the same PC change any time."""
    return turn_refusal(view) if view.state is ThreadState.LIVE else None


def hand_off_refusal(view: PathView) -> ActionRefusal | None:
    """The host role changes hands, by an accepted offer or an approved request, on an open
    Run with no turn open (`offers._hand_off`); who decides is the offer's."""
    return closed_refusal(view) or turn_refusal(view)


def take_hosting_refusal(view: PathView, actor: str, *, may_propose: bool) -> ActionRefusal | None:
    """Ask to host an open Run, on one's own PC: someone who doesn't host it yet and may
    propose changes (`offers.request_host`)."""
    if view.state is ThreadState.CLOSED:
        return ActionRefusal.CLOSED
    if actor == view.host:
        return ActionRefusal.ALREADY_HOST
    return None if may_propose else ActionRefusal.NO_PROPOSE_PERMISSION


def route_refusal(view: PathView, actor: str, *, serves_participants: bool) -> ActionRefusal | None:
    """An agent turn runs on its requester's own route (FR-THREAD-4 as amended by R2; Q-101)."""
    if runs_for(actor, host=view.host, serves_participants=serves_participants):
        return None
    return ActionRefusal.NOT_OWN_ROUTE


def turn_refusal(view: PathView) -> ActionRefusal | None:
    return ActionRefusal.TURN_OPEN if view.open_turn is not None else None


def request_refusal(view: PathView) -> ActionRefusal | None:
    """One person step waits at a time; a second request would leave the first unanswerable."""
    return ActionRefusal.REQUEST_WAITING if view.open_human_step is not None else None


def run_step_refusal(
    view: PathView, actor: str, step: OutlineStep, *, serves_participants: bool
) -> ActionRefusal | None:
    """Run, rerun or try a step again (`Conversation.request_turn`): whoever may write, with no
    turn open; an agent step on the requester's own route, a person step while no other waits.
    Whether its inputs are ready is its plan's, not a permission."""
    refusal = write_refusal(view, actor) or turn_refusal(view)
    if refusal is not None:
        return refusal
    if step.kind == "agent":
        return route_refusal(view, actor, serves_participants=serves_participants)
    if step.kind == "human":
        return request_refusal(view)
    return None


def skip_refusal(view: PathView, step_key: str) -> ActionRefusal | None:
    """A step may be skipped by its state machine; while in progress only the person step that
    waits, with no turn open on it (FR-WF-4)."""
    progress = view.step_progress.get(step_key)
    if progress is None or StepProgressEvent.SKIP not in STEP_PROGRESS_STATE_MACHINE.allowed_events(
        progress.state
    ):
        return ActionRefusal.STEP_NOT_SKIPPABLE
    if progress.state is not StepProgressState.IN_PROGRESS:
        return None
    if view.open_turn is not None and view.open_turn.step_key == step_key:
        return ActionRefusal.TURN_OPEN
    waiting = view.open_human_step
    if waiting is not None and waiting.step_key == step_key:
        return None
    return ActionRefusal.STEP_NOT_SKIPPABLE


RUN_TARGET_STATES = frozenset({StepProgressState.NOT_DUE, StepProgressState.DUE})


def run_to_refusal(view: PathView, step_key: str | None) -> ActionRefusal | None:
    """A run to a step (F100) needs an active Workflow and a step of it that has not run yet;
    no step stops the run."""
    if view.workflow is None or not view.workflow_active:
        return ActionRefusal.NO_ACTIVE_WORKFLOW
    if step_key is None:
        return None
    progress = view.step_progress.get(step_key)
    if progress is not None and progress.state not in RUN_TARGET_STATES:
        return ActionRefusal.STEP_ALREADY_RAN
    return None
