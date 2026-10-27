"""The runner's decision: a pure function over the folded path (threads.md T-7).

`decide(view, outline)` says what should happen next and nothing else. The runner service
writes the decision as a conditional append on the view's last entry number, so two
tasks that decide at once cannot both write, and a step is never requested twice.

Order: an open turn or a closed Thread means nothing. With an active Workflow, the first
due step is considered: a human step is requested; an `automatic` agent step is requested
with the pending messages, but only if it became due through progress in this Thread.
Otherwise pending messages give a `reply` turn; a waiting human step or `on_request`
step does not hold the conversation up. A candidate the log already records a problem
for (`blocked_candidates`) is not tried again until something changes. A Thread without
an attached connector requests no agent turn: it waits until the host attaches one. A step
whose turn failed only because the connector no longer had its agent session, before any
provider was contacted, is requested once more (T-5); the session record is closed, so
the new turn is `fresh`.

A tool step (processes.md P-1) is a turn too: an `automatic` one is requested like an agent
step, with no messages handed over. A built-in tool runs on the server and needs no
connector; an item tool runs on the host's connector and waits for it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import StepStart, at_step
from dmw.threads.domain.answering import pending_messages
from dmw.threads.domain.lifecycles import StepProgressState, ThreadState
from dmw.threads.protocol.turns import TurnKind

if TYPE_CHECKING:
    from dmw.threads.domain.answering import UncoveredMessage
    from dmw.threads.domain.path_types import PathView, WorkflowOutline


@dataclass(frozen=True, slots=True)
class RequestAgentTurn:
    turn_kind: TurnKind
    step_key: str | None
    covers: tuple[UncoveredMessage, ...]
    candidate: str


@dataclass(frozen=True, slots=True)
class RequestToolTurn:
    step_key: str
    candidate: str


@dataclass(frozen=True, slots=True)
class RequestHumanStep:
    step_key: str
    candidate: str


@dataclass(frozen=True, slots=True)
class CompleteWorkflow:
    """Every step is done or skipped: record the Workflow as completed."""


@dataclass(frozen=True, slots=True)
class NoDecision:
    """Nothing to do now."""


type Decision = (
    RequestAgentTurn | RequestToolTurn | RequestHumanStep | CompleteWorkflow | NoDecision
)

NOTHING = NoDecision()


def step_candidate(step_key: str) -> str:
    return f"step:{step_key}"


def reply_candidate(last_message: int) -> str:
    return f"reply:{last_message}"


def decide(view: PathView, outline: WorkflowOutline | None) -> Decision:
    if view.state is ThreadState.CLOSED or view.open_turn is not None:
        return NOTHING
    pending = pending_messages(view.uncovered_messages, view.settings.answering_policy)
    if outline is not None and view.workflow_active and view.workflow == str(outline.workflow):
        workflow_decision = _workflow_decision(view, outline, pending)
        if workflow_decision is not None:
            return workflow_decision
    if pending and view.attached_connector is not None:
        candidate = reply_candidate(pending[-1].number)
        if candidate not in view.blocked_candidates:
            return RequestAgentTurn(
                turn_kind=TurnKind.REPLY, step_key=None, covers=pending, candidate=candidate
            )
    return NOTHING


def _workflow_decision(  # noqa: PLR0911 - each rule ends the decision
    view: PathView, outline: WorkflowOutline, pending: tuple[UncoveredMessage, ...]
) -> Decision | None:
    states = [view.step_progress[step.key].state for step in outline.steps]
    if not view.workflow_completed and all(
        state in {StepProgressState.DONE, StepProgressState.SKIPPED} for state in states
    ):
        return CompleteWorkflow()
    for step in outline.steps:
        progress = view.step_progress[step.key]
        retry = progress.state is StepProgressState.FAILED and progress.retry_fresh
        if retry and view.attached_connector is not None:
            candidate = f"{step_candidate(step.key)}:fresh"
            if candidate not in view.blocked_candidates:
                return RequestAgentTurn(
                    turn_kind=TurnKind.STEP, step_key=step.key, covers=pending, candidate=candidate
                )
        if progress.state is not StepProgressState.DUE:
            continue
        candidate = step_candidate(step.key)
        if not progress.automatic_eligible or candidate in view.blocked_candidates:
            return None
        if (
            step.kind != "human"
            and not step.asks_person <= at_step(view.start_values, step.key).keys()
        ):
            return None  # a person gives an input first, then runs it (F33, point 8)
        if step.kind == "human":
            if view.open_human_step is not None:
                return None
            return RequestHumanStep(step_key=step.key, candidate=candidate)
        if step.kind == "tool":
            connector_ready = step.runs_on_server or view.attached_connector is not None
            if step.start is StepStart.AUTOMATIC and connector_ready:
                return RequestToolTurn(step_key=step.key, candidate=candidate)
            return None
        if step.start is StepStart.AUTOMATIC and view.attached_connector is not None:
            return RequestAgentTurn(
                turn_kind=TurnKind.STEP, step_key=step.key, covers=pending, candidate=candidate
            )
        return None
    return None
