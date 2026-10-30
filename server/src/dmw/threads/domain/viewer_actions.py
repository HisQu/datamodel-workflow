"""What one person may do in a Run now (W-22 slice 2, P3/P8): the viewer section of the overview
and of that person's live state, built for each caller and never broadcast. Pure.

Each action is decided by the same rule its command's guard raises from (`action_rules.py`), with
module A's permission given as a value, so an offer and its command never disagree. A refused
action carries its reason; the web keeps it visible and says why, and where it can be done.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from pydantic import Field

from dmw.threads.domain.action_rules import (
    ActionRefusal,
    answer_refusal,
    route_refusal,
    turn_refusal,
    write_refusal,
)
from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView


class ViewerActionName(StrEnum):
    POST_MESSAGE = "post_message"
    REQUEST_REPLY = "request_reply"
    """Ask the agent again without a new message, as "Try again" and "Try with DMW only" do."""
    CANCEL_TURN = "cancel_turn"
    ANSWER_REQUEST = "answer_request"
    """Answer the person step that waits, by whoever may write; a review's or a memory's owner
    answers through its own view, which decides by its owner's rules."""


class ViewerAction(ThreadsModel):
    action: ViewerActionName
    target: str | None = None
    """The open turn's ID, or the waiting request's entry number."""
    refusal: ActionRefusal | None = None
    """Why it is not open to this person now; `None` when it is."""


class ThreadViewer(ThreadsModel):
    """What the person reading may do now, by the Run's rules and their project permission."""

    actions: list[ViewerAction] = Field(default_factory=list)


def thread_viewer(
    view: PathView, actor: str, *, may_comment: bool, serves_participants: bool
) -> ThreadViewer:
    """`may_comment`: module A lets `actor` write in the project's Runs (COMMENT), which every
    write command's route requires."""

    def written(*refusals: ActionRefusal | None) -> ActionRefusal | None:
        if not may_comment:
            return ActionRefusal.NO_COMMENT_PERMISSION
        return next((refusal for refusal in refusals if refusal is not None), None)

    writing = write_refusal(view, actor)
    actions = [
        ViewerAction(action=ViewerActionName.POST_MESSAGE, refusal=written(writing)),
        ViewerAction(
            action=ViewerActionName.REQUEST_REPLY,
            refusal=written(
                writing,
                turn_refusal(view),
                route_refusal(view, actor, serves_participants=serves_participants),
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
    return ThreadViewer(actions=actions)
