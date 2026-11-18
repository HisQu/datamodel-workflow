"""Module C's own rules about who may write when (threads.md T-8), raised as problems. The
decisions are `domain/action_rules.py`'s, which the viewer section offers actions by (W-22 slice
2), so a command and its offer never disagree. Project permissions are module A's and checked by
the API before a service is called."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.action_rules import (
    ActionRefusal,
    closed_refusal,
    host_refusal,
    request_refusal,
    route_refusal,
    turn_refusal,
    write_refusal,
)
from dmw.threads.domain.lifecycles import ThreadState

if TYPE_CHECKING:
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.path_types import PathView


def may_write(view: PathView, actor: UserId) -> bool:
    """While saved, only the host appends; others read and fork. Closed is read-only."""
    return write_refusal(view, str(actor)) is None


def require_writer(view: PathView, actor: UserId) -> None:
    """While saved, only the host appends; others read and fork. Closed is read-only."""
    match write_refusal(view, str(actor)):
        case ActionRefusal.CLOSED:
            raise DmwError(
                ErrorCode.THREAD_NOT_LIVE,
                "The Thread is closed; fork it to go on.",
                details={"state": view.state.value},
            )
        case ActionRefusal.SAVED_NOT_HOST:
            raise DmwError(
                ErrorCode.THREAD_NOT_LIVE,
                "The Thread is saved: only its host may write until it is live again. Fork it "
                "to go on now.",
                details={"state": view.state.value},
            )
        case _:
            return


def require_not_closed(view: PathView) -> None:
    """For answers whose owner decides who may give them, not the Thread's host: a memory
    review (ADR-0031 D5), like a change set review (ADR-0026 D2), is answered by whoever
    may decide, also while the Thread is saved. Closed is read-only."""
    if view.state is ThreadState.CLOSED:
        raise DmwError(
            ErrorCode.THREAD_NOT_LIVE,
            "The Thread is closed; its steps can no longer be answered.",
            details={"state": view.state.value},
        )


def require_open_for_hosting(view: PathView) -> None:
    """The host role is offered and asked for only on an open Run: a closed one is forked
    instead. A completed process schema doesn't end a Run (Sol's fix check on a4086e0a7)."""
    closed = closed_refusal(view)
    if closed is not None:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The Run is closed; fork it to carry on.",
            details={"state": view.state.value, "refusal": closed.value},
        )


def require_host(view: PathView, actor: UserId) -> None:
    if host_refusal(view, str(actor)) is not None:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Only the Thread's host may do this.",
            details={"resource_kind": "thread", "rule": "host_only"},
        )


def require_own_route(view: PathView, actor: UserId, *, serves_participants: bool) -> None:
    """An agent turn runs on its requester's own route (FR-THREAD-4 as amended by R2;
    Q-101): the host's connector runs another participant's turn only when it serves
    participants (a server host)."""
    if route_refusal(view, str(actor), serves_participants=serves_participants) is not None:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Your turns run on your own agent: take over the Thread to run this.",
            details={"resource_kind": "thread", "rule": "own_route"},
        )


def require_no_open_turn(view: PathView) -> None:
    if turn_refusal(view) is not None and view.open_turn is not None:
        raise DmwError(
            ErrorCode.THREAD_BUSY,
            "An agent turn is open in this Thread; wait for it or cancel it.",
            details={"turn_id": view.open_turn.turn_id},
        )


def require_no_open_human_step(view: PathView) -> None:
    """One human step waits at a time; a second request would leave the first unanswerable."""
    if request_refusal(view) is not None and view.open_human_step is not None:
        raise DmwError(
            ErrorCode.THREAD_BUSY,
            "A human step is waiting for an answer; answer it first.",
            details={"human_step_entry": view.open_human_step.request_entry},
        )


def thread_not_found(thread_id: object) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No Thread has this ID.",
        details={"resource_kind": "thread", "thread_id": str(thread_id)},
    )
