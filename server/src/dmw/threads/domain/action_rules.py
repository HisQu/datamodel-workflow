"""Module C's rules about who may act when in a Run (threads.md T-8), as pure decisions that name
their reason (W-22 slice 2). The command guards (`services/thread_log/guards.py`) raise from them
and the viewer section offers actions by them, so an offer and its command never disagree.

Project permissions are module A's: the API checks them before a command, and the viewer section
gets them as values.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.threads.domain.answering import request_audience, runs_for
from dmw.threads.domain.lifecycles import ThreadState

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView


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
