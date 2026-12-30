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
    run_to_refusal,
    skip_refusal,
    turn_refusal,
    write_refusal,
)
from dmw.threads.domain.lifecycles import (
    STEP_PROGRESS_STATE_MACHINE,
    StepProgressEvent,
    StepProgressState,
    ThreadState,
)

if TYPE_CHECKING:
    from dmw.content.public.process import NeededSteps
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.path_types import PathView, WorkflowOutline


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


def invalid_binding(*, field: str, rule: str) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        f"The binding {field} {rule}.",
        details={"field": f"bindings.{field}", "rule": rule},
    )


def require_skippable(view: PathView, step_key: str, needed: NeededSteps) -> None:
    """The step's state machine allows a skip; while in progress, only a human step waiting
    for an answer is skipped, and a running turn is cancelled first (FR-WF-4); and no later
    step requires what it delivers (`skip_refusal`)."""
    progress = view.step_progress.get(step_key)
    if progress is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The Thread's Workflow has no step with this key.",
            details={"resource_kind": "step", "step_key": step_key},
        )
    refusal = skip_refusal(view, step_key, needed)
    if refusal is ActionRefusal.TURN_OPEN:
        require_no_open_turn(view)
    if refusal is ActionRefusal.STEP_OUTPUT_NEEDED:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "A later step requires what this step delivers: run it instead.",
            details={"step_key": step_key, "needed_by": ", ".join(sorted(needed[step_key]))},
        )
    if refusal is not ActionRefusal.STEP_NOT_SKIPPABLE:
        return
    if progress.state is not StepProgressState.IN_PROGRESS:
        STEP_PROGRESS_STATE_MACHINE.apply(progress.state, StepProgressEvent.SKIP)
    raise DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION,
        "Only a human step waiting for an answer is skipped while it is in progress.",
        details={"state_machine": "step_progress", "step_key": step_key},
    )


def require_deferrable(
    view: PathView, outline: WorkflowOutline | None, step_key: str, needed: NeededSteps
) -> None:
    """A batch's review at the end defers a waiting step by the skip's rules: never one whose
    output a later step requires (D1), and its review is taken up where the result is
    accepted (ADR-0047, D3). A
    step that accepts knowledge data is never deferred, requested or not: that is where a
    deferred review is taken up."""
    step = None if outline is None else outline.step(step_key)
    if step is not None and step.decides_results:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "A step that accepts knowledge data is never deferred: it waits for its curators.",
            details={"step_key": step_key},
        )
    require_skippable(view, step_key, needed)


def require_run_target(view: PathView, step_key: str | None) -> None:
    """A run to a step (F100) needs an active Workflow and a step of it that has not run yet;
    no step stops the run."""
    refusal = run_to_refusal(view, step_key)
    if refusal is ActionRefusal.NO_ACTIVE_WORKFLOW:
        raise DmwError(ErrorCode.INVALID_VALUE, "The Thread follows no active Workflow.")
    if step_key is None:
        return
    if view.step_progress.get(step_key) is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The Thread's Workflow has no step with this key.",
            details={"resource_kind": "step", "step_key": step_key},
        )
    if refusal is ActionRefusal.STEP_ALREADY_RAN:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The Workflow runs only to a step that has not run yet.",
            details={"state_machine": "step_progress", "step_key": step_key},
        )
