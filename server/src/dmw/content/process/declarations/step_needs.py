"""Which later inputs only a step's output fills: what a run may not skip (the draft record
"A step can be skipped only when no later step needs what it delivers", D1; Johannes,
13 Nov 20:12: "How can we guarantee inputs that previous steps deliver otherwise"; built
provisionally, awaiting acceptance). Module B's step plans decide it (`input_sources.py`);
a Thread asks it with what has run, the process graph with nothing run. Pure.

A later input needs the step when it is required and, with every step settled on what it
gave so far, nothing fills it: no run's value, no output at hand, no output carried in, no
default. An input a default covers, or an optional one, needs nothing; nor does one whose
wire has its output already. A wire names an earlier step only, so whatever needs a step
comes after it.

A review passed over hands on what it reviewed (`value_sources.handed_on`, ADR-0047 D3):
an input that reads its result needs the step it reviewed, not the review.
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.value_sources import (
    ValueSource,
    handed_on,
    reviewed_wires,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from dmw.content.process.declarations.input_sources import StepPlan, WiringFacts
    from dmw.content.process.flattening import FlatWorkflow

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
    once here as if every step had settled with what it gave so far, each review passed
    over."""
    reviewed = reviewed_wires(flat)
    settled = replace(
        facts,
        settled=facts.settled | {step.key for step in flat.steps},
        handed_on=handed_on(reviewed, reviewed.keys(), facts.produced),
    )
    needed: dict[str, set[str]] = {}
    for plan in plans(settled):
        for planned in plan.inputs:
            wire = planned.wired_from
            if wire is None or planned.source is not ValueSource.MISSING:
                continue
            if planned.declaration.required:
                destination = f"{plan.key}{DESTINATION_SEPARATOR}{planned.declaration.name}"
                needed.setdefault(settled.handed_on.get(wire, wire)[0], set()).add(destination)
    return MappingProxyType({key: frozenset(inputs) for key, inputs in needed.items()})
