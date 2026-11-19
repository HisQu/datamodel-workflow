"""Which later inputs only a step's output fills: what a run may not skip (the draft record
"A step can be skipped only when no later step needs what it delivers", D1; Johannes,
13 Nov 20:12: "How can we guarantee inputs that previous steps deliver otherwise"; built
provisionally, awaiting acceptance). Module B's step plans decide it (`input_sources.py`);
a Thread asks it with what has run, the process graph with nothing run. Pure.

A later input needs the step when it is required and, with every step settled on what it
gave so far, nothing fills it: no run's value, no output at hand, no output carried in, no
default. An input a default covers, or an optional one, needs nothing; nor does one whose
wire has its output already. Nor does a step's input along the chain of reviews an acceptance
step decides: acceptance takes up each review of its result's chain that was passed over
(ADR-0047, D3), so a batch's "review at the end" defers them. A wire names an earlier step
only, so whatever needs a step comes after it.
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.step_responses import DecideResultsResponse, ReviewOutputResponse
from dmw.content.process.steps import HumanStepDefinition

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from dmw.content.process.declarations.input_sources import StepPlan, WiringFacts
    from dmw.content.process.flattening import FlatStep, FlatWorkflow

type NeededSteps = Mapping[str, frozenset[str]]
"""Flat step key → the later steps' required inputs, by destination, that only its output
fills. A step it doesn't list may be skipped."""

NOTHING_NEEDED: Final[NeededSteps] = MappingProxyType({})


def needed_steps(
    flat: FlatWorkflow,
    plans: Callable[[WiringFacts], Sequence[StepPlan]],
    facts: WiringFacts,
) -> NeededSteps:
    """`plans`: the Workflow's step plans with given facts (`WorkflowPlanner.plans`), planned
    once here as if every step had settled with what it gave so far."""
    settled = replace(facts, settled=facts.settled | {step.key for step in flat.steps})
    taken_up = _taken_up_by_acceptance(flat)
    needed: dict[str, set[str]] = {}
    for plan in plans(settled):
        for planned in plan.inputs:
            wire = planned.wired_from
            if wire is None or planned.source is not ValueSource.MISSING:
                continue
            destination = f"{plan.key}{DESTINATION_SEPARATOR}{planned.declaration.name}"
            if planned.declaration.required and destination not in taken_up:
                needed.setdefault(wire[0], set()).add(destination)
    return MappingProxyType({key: frozenset(inputs) for key, inputs in needed.items()})


def _taken_up_by_acceptance(flat: FlatWorkflow) -> frozenset[str]:
    """The inputs, by destination, that read a review in the chain an acceptance step decides:
    the acceptance step's own, and each review's of the review before it."""
    steps = {step.key: step for step in flat.steps}
    taken_up: set[str] = set()
    for step in flat.steps:
        definition = step.definition
        if not (
            isinstance(definition, HumanStepDefinition)
            and isinstance(definition.response, DecideResultsResponse)
        ):
            continue
        reader, name = step, definition.response.input
        # Each wire names an earlier step, so the walk ends.
        while (wire := reader.input_bindings.get(name)) is not None and (
            reviewed := _reviewed_input(steps.get(wire[0]))
        ) is not None:
            taken_up.add(f"{reader.key}{DESTINATION_SEPARATOR}{name}")
            reader, name = steps[wire[0]], reviewed
    return frozenset(taken_up)


def _reviewed_input(step: FlatStep | None) -> str | None:
    """The input a review step reviews; `None` for any other step."""
    if step is None:
        return None
    definition = step.definition
    if isinstance(definition, HumanStepDefinition) and isinstance(
        definition.response, ReviewOutputResponse
    ):
        return definition.response.input
    return None
