"""What an item's child Thread shows, folded from its path (pure; threads.md T-7).

The batch never decides for a child Thread: the child's own runner requests its steps.
The batch only reads the child's folded view and moves the item's state to match, so the
log stays the one truth (threads.md T-1) and the item record is a projection of it.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import StepStart
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    RecordedProblem,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView, PersonInputs, WorkflowOutline
    from dmw.threads.protocol.turns import TurnUsage

REFUSED_BEFORE_WORK: Final = frozenset(
    {
        ErrorCode.PROVIDER_RATE_LIMITED.identifier,
        ErrorCode.PROVIDER_INSUFFICIENT_CREDITS.identifier,
        ErrorCode.PROVIDER_AUTHENTICATION_FAILED.identifier,
    }
)
"""Provider answers that refuse a call before any work is done, so nothing was paid: the
item waits for its next attempt instead of failing."""
INTERRUPTIONS: Final = frozenset(
    {
        ErrorCode.TURN_INTERRUPTED.identifier,
        ErrorCode.CONNECTOR_LOST.identifier,
    }
)
"""Failures of the PC, not of the step: they never count towards a run of failures."""
WITHDRAWN: Final = ErrorCode.ITEM_WITHDRAWN.identifier
"""A bad apple the Workflow runs was withdrawn (process-governance.md PG-6): the item stops,
the batch pauses, and it never counts towards a run of failures."""


class ChildStatus(StrEnum):
    RUNNING = "running"
    WAITING_FOR_HUMAN = "waiting_for_human"
    DONE = "done"
    FAILED = "failed"
    REFUSED = "refused"
    """The provider refused the call before doing any work (`REFUSED_BEFORE_WORK`)."""


class ItemProblem(RecordedProblem):
    """An item's problem: the whole problem the log keeps (NFR-5), and the step it is about."""

    step_key: str | None = None

    @classmethod
    def at_step(cls, problem: RecordedProblem, step_key: str | None) -> ItemProblem:
        return cls(
            code=problem.code,
            title=problem.title,
            status=problem.status,
            detail=problem.detail,
            details=problem.details,
            step_key=step_key,
        )


@dataclass(frozen=True, slots=True)
class UsageSum:
    """Usage of every finished turn of one child Thread. Unknown stays `None` (T-12)."""

    turns: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost: Mapping[str, float] = field(default_factory=dict)
    """Currency → amount, for the turns that reported a cost."""

    def plus(self, usage: TurnUsage) -> UsageSum:
        total = usage.total
        cost = dict(self.cost)
        if total.cost is not None:
            cost[total.cost.currency] = cost.get(total.cost.currency, 0.0) + total.cost.amount
        return UsageSum(
            turns=self.turns + 1,
            input_tokens=_add(self.input_tokens, total.input_tokens),
            output_tokens=_add(self.output_tokens, total.output_tokens),
            cost=cost,
        )

    def merged(self, other: UsageSum) -> UsageSum:
        cost: defaultdict[str, float] = defaultdict(float)
        for source in (self.cost, other.cost):
            for currency, amount in source.items():
                cost[currency] += amount
        return UsageSum(
            turns=self.turns + other.turns,
            input_tokens=_add(self.input_tokens, other.input_tokens),
            output_tokens=_add(self.output_tokens, other.output_tokens),
            cost=dict(cost),
        )


@dataclass(frozen=True, slots=True)
class StepTurn:
    step_key: str
    turn_id: str
    outcome: TurnOutcome | None
    """`None` while the turn is open."""


@dataclass(frozen=True, slots=True)
class ChildObservation:
    status: ChildStatus
    waiting_step: str | None
    """The step waiting for a person, if one is: a human step waiting for an answer, a due
    `on_request` step waiting to be started, or a due step waiting for an input a person
    gives. A batch that skips human steps skips it."""
    problem: ItemProblem | None
    usage: UsageSum
    turns: tuple[StepTurn, ...]
    """Every step turn the child requested, in order: the explicit identity of its calls."""


def observe_child(  # noqa: PLR0911 - one return per status
    view: PathView,
    outline: WorkflowOutline | None,
    person_inputs: PersonInputs,
    path: Sequence[ThreadEntry],
    *,
    handed_on: frozenset[str] = frozenset(),
) -> ChildObservation:
    """The item's status as its child Thread's log says it. Running and failed work comes
    before completion: a rerun clears completion, and an open turn or a failed step is
    never reported done (E-02). `person_inputs` and `handed_on`, as the child's runner
    decides with them."""
    usage, turns, last_problem = _fold_turns(path)
    waiting = (
        view.open_human_step.step_key
        if view.open_human_step is not None
        else _step_waiting_for_a_person(view, outline, person_inputs, handed_on)
    )

    def observed(status: ChildStatus, problem: ItemProblem | None = None) -> ChildObservation:
        return ChildObservation(
            status=status, waiting_step=waiting, problem=problem, usage=usage, turns=turns
        )

    if view.open_turn is not None:
        return observed(ChildStatus.RUNNING)
    for key, progress in view.step_progress.items():
        if progress.state is StepProgressState.FAILED and not progress.retry_fresh:
            # A step fails by its last turn failing, being cancelled, or completing without
            # the step's required output (path_fold, T-7); only the last leaves no problem.
            problem = last_problem.get(key) or ItemProblem.at_step(
                RecordedProblem.of(
                    DmwError(
                        ErrorCode.OUTPUT_MISSING,
                        "The step's turn completed without the step's required output.",
                    )
                ),
                key,
            )
            if problem.code in REFUSED_BEFORE_WORK:
                return observed(ChildStatus.REFUSED, problem)
            return observed(ChildStatus.FAILED, problem)
    if view.workflow_completed and view.open_human_step is None:
        return observed(ChildStatus.DONE)
    blocked = _blocked_problem(view, path)
    if blocked is not None:
        return observed(ChildStatus.FAILED, blocked)
    if waiting is not None:
        return observed(ChildStatus.WAITING_FOR_HUMAN)
    return observed(ChildStatus.RUNNING)


def _fold_turns(
    path: Sequence[ThreadEntry],
) -> tuple[UsageSum, tuple[StepTurn, ...], dict[str, ItemProblem]]:
    usage = UsageSum()
    requested: dict[str, str] = {}
    """Turn ID → step key."""
    outcomes: dict[str, TurnOutcome] = {}
    problems: dict[str, ItemProblem] = {}
    order: list[str] = []
    for entry in path:
        payload = entry.payload
        if isinstance(payload, TurnRequestedPayload | ToolTurnRequestedPayload):
            if payload.step_key is not None:
                requested[payload.turn_id] = payload.step_key
                order.append(payload.turn_id)
        elif isinstance(payload, TurnFinishedPayload | ToolTurnFinishedPayload):
            usage = usage.plus(payload.usage)
            outcomes[payload.turn_id] = payload.outcome
            key = requested.get(payload.turn_id)
            if key is not None and payload.outcome is TurnOutcome.COMPLETED:
                problems.pop(key, None)
            elif key is not None:
                problems[key] = _problem(payload.problem, key, payload.provider_contact)
    turns = tuple(
        StepTurn(step_key=requested[turn_id], turn_id=turn_id, outcome=outcomes.get(turn_id))
        for turn_id in order
    )
    return usage, turns, problems


def _problem(
    recorded: RecordedProblem | None, step_key: str, contact: ProviderContact
) -> ItemProblem:
    if recorded is None:
        detail = "The turn ended without a result."
        if contact is ProviderContact.POSSIBLE:
            detail += " The provider may have been reached, so it is not repeated by itself."
        # The registry's code for a turn that ended without a result, as the server records it
        # (server_keys/turn_execution.py).
        recorded = RecordedProblem.of(DmwError(ErrorCode.AGENT_FAILED, detail))
    return ItemProblem.at_step(recorded, step_key)


def _blocked_problem(view: PathView, path: Sequence[ThreadEntry]) -> ItemProblem | None:
    """A step whose preparation failed (a `problem` entry blocks it) cannot go on by
    itself: the item fails with that problem, and a retry starts it again."""
    blocked_steps = {
        candidate.removeprefix("step:")
        for candidate in view.blocked_candidates
        if candidate.startswith("step:")
    }
    if not blocked_steps:
        return None
    for entry in reversed(path):
        payload = entry.payload
        if (
            isinstance(payload, ProblemPayload)
            and payload.concerns.candidate is not None
            and payload.concerns.candidate.removeprefix("step:") in blocked_steps
        ):
            return ItemProblem.at_step(payload.problem, payload.concerns.step_key)
    return None


def _step_waiting_for_a_person(
    view: PathView,
    outline: WorkflowOutline | None,
    person_inputs: PersonInputs,
    handed_on: frozenset[str],
) -> str | None:
    """The first due step a participant has to act on: one that starts on request, one a
    person still gives an input to (F33), or one only a passed-over review's hand-on fills,
    as the runner waits for it."""
    if outline is None:
        return None
    for step in outline.steps:
        progress = view.step_progress.get(step.key)
        if (
            progress is not None
            and progress.state is StepProgressState.DUE
            and (
                step.start is StepStart.ON_REQUEST
                or person_inputs.get(step.key)
                or step.key in handed_on
            )
        ):
            return step.key
    return None


def _add(left: int | None, right: int | None) -> int | None:
    if left is None:
        return right
    if right is None:
        return left
    return left + right
