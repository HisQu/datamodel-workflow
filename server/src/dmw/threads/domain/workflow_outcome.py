"""Whether a run did what its Workflow promises (W-22): the Workflow's outcome conditions
(module B's `outcome_conditions`, resolved to flat steps and parts by its flattening, so a
condition on a nested use's export reads the inner step) read against the path's recorded
evidence. Pure.

A condition reads only its step's current attempt: the step is done and its output came after
the step's latest request, so a rerun, a fork's reset or a switch never lends it an earlier
attempt's output. A change set's merge is read from module B's latest outcome notice for that
change set, whatever its place in the log: B delivers notices apart from the review answer
(`review_outcomes.py`), and a merged change set stays merged. What the evidence says is kept as
its owner wrote it: module D's report status, B's outcome, the chosen option.

A run whose Workflow declares nothing is `not_declared`: it shows its completion only.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    ChangeSetMerged,
    CheckPasses,
    ChoiceMade,
    OutcomeCondition,
    ValueKind,
)
from dmw.content.public.versioning import ChangeSetEvent
from dmw.kernel.checks import CheckStatus
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import ChangeSetResult, ToolValueOutput
from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.process import ResolvedOutcome
    from dmw.threads.domain.path_types import PartOutput, PathView


class ConditionState(StrEnum):
    SATISFIED = "satisfied"
    UNSATISFIED = "unsatisfied"
    UNDETERMINED = "undetermined"
    """The current attempt recorded nothing that decides it yet, or what it recorded is
    neither a pass nor a failure, such as a check that could not run."""


class OutcomeState(StrEnum):
    SATISFIED = "satisfied"
    """Every condition is met."""
    UNSATISFIED = "unsatisfied"
    """At least one condition is not met."""
    UNDETERMINED = "undetermined"
    NOT_DECLARED = "not_declared"
    """The Workflow declares no outcome: the run shows its completion only, never success."""


class ConditionOutcome(ThreadsModel):
    condition: OutcomeCondition
    """The condition, as the Workflow declares it."""
    state: ConditionState
    found: str | None = None
    """What the evidence says, as its owner wrote it: the check report's status, the change
    set's outcome, or the chosen option."""
    evidence_entry: int | None = None
    """The entry that shows it: B's outcome notice for a change set, else the step's output."""


class WorkflowOutcome(ThreadsModel):
    state: OutcomeState
    conditions: tuple[ConditionOutcome, ...] = ()


NOT_DECLARED: Final = WorkflowOutcome(state=OutcomeState.NOT_DECLARED)
_CHECK_STATES: Final = {
    CheckStatus.PASSED.value: ConditionState.SATISFIED,
    CheckStatus.FAILED.value: ConditionState.UNSATISFIED,
}
_CHANGE_SET_STATES: Final = {
    ChangeSetEvent.MERGE: ConditionState.SATISFIED,
    ChangeSetEvent.SCRAP: ConditionState.UNSATISFIED,
}


def workflow_outcome(
    conditions: Sequence[ResolvedOutcome] | None, view: PathView
) -> WorkflowOutcome:
    """The outcome of the run on `view`'s path, for the conditions its Workflow declares, each
    read at the flat step and part module B resolved it to (ADR-0043 D7)."""
    if not conditions:
        return NOT_DECLARED
    outcomes = tuple(_condition_outcome(condition, view) for condition in conditions)
    states = {outcome.state for outcome in outcomes}
    if ConditionState.UNSATISFIED in states:
        state = OutcomeState.UNSATISFIED
    elif ConditionState.UNDETERMINED in states:
        state = OutcomeState.UNDETERMINED
    else:
        state = OutcomeState.SATISFIED
    return WorkflowOutcome(state=state, conditions=outcomes)


def _condition_outcome(resolved: ResolvedOutcome, view: PathView) -> ConditionOutcome:
    condition = resolved.condition
    output = _current_output(view, resolved.step, resolved.part)
    if output is None:
        return ConditionOutcome(condition=condition, state=ConditionState.UNDETERMINED)
    found: str | None = None
    state = ConditionState.UNDETERMINED
    evidence = output.entry
    match condition:
        case CheckPasses():
            found = check_report_status(output)
            if found is not None:
                state = _CHECK_STATES.get(found, ConditionState.UNDETERMINED)
        case ChangeSetMerged():
            change_set = output.structured
            noticed = (
                view.change_set_outcomes.get(change_set.change_set_id)
                if isinstance(change_set, ChangeSetResult)
                else None
            )
            if noticed is not None:
                found = noticed.notice.outcome.value
                state = _CHANGE_SET_STATES.get(noticed.notice.outcome, ConditionState.UNDETERMINED)
                evidence = noticed.entry
        case ChoiceMade():
            found = output.text
            state = (
                ConditionState.SATISFIED
                if found == condition.choice
                else ConditionState.UNSATISFIED
            )
    return ConditionOutcome(condition=condition, state=state, found=found, evidence_entry=evidence)


def check_report_status(output: PartOutput) -> str | None:
    """The status a check report says, as module D wrote it (`CheckStatus`); `None` for an output
    that is no check report. The one reader of it, for the declared outcome and a step's state."""
    report = output.structured
    if (
        output.kind is not ValueKind.CHECK_REPORT
        or not isinstance(report, ToolValueOutput)
        or not isinstance(report.value, dict)
    ):
        return None
    status = report.value.get("status")
    return status if isinstance(status, str) else None


def _current_output(view: PathView, step: str, part: str) -> PartOutput | None:
    """The part's output of the step's current attempt, once the step is done."""
    progress = view.step_progress.get(step)
    if progress is None or progress.state is not StepProgressState.DONE:
        return None
    return view.attempt_output(step, part)
