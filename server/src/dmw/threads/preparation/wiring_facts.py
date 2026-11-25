"""What a Thread tells module B about its Workflow's steps (ADR-0032 D7; Johannes, 27 Oct,
point 8; built provisionally, awaiting acceptance): what its bindings are, which step
parts have an output and a preview of each (F56: what has a value is shown), which steps
settled, the start's values and a failed step's retry's, and the outputs a switch carried
into its inputs (F126).
Module B decides from
these where each input's value comes from and what each step waits for
(`input_sources.py`); nothing here decides that. Pure.
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.public.process import (
    BaseType,
    GivenType,
    NeededSteps,
    ValueSource,
    WiringFacts,
    as_destinations,
    at_step,
    needed_steps,
)
from dmw.kernel.refs import SEGMENT_SEPARATOR, SegmentRef
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.projected_values import projected_value

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.public.process import WorkflowPlanner
    from dmw.threads.domain.path_types import PathView, PersonInputs
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.preparation.turn_builder import TurnPlan

_SETTLED = frozenset({StepProgressState.DONE, StepProgressState.SKIPPED})


def available_types(bindings: ThreadBindings) -> tuple[GivenType, ...]:
    """What the Thread's bindings put at hand: its entries (`entry_types`); its corpus; its
    source version."""
    given = list(entry_types(bindings))
    if bindings.corpus_version is not None:
        given.append(GivenType(types=(BaseType.CORPUS.value,)))
    if bindings.source_version is not None:
        given.append(GivenType(types=(BaseType.SOURCE_VERSION.value,)))
    return tuple(given)


def entry_types(bindings: ThreadBindings) -> tuple[GivenType, ...]:
    """The entries a Thread starts from: its subject, a document or a segment of its type;
    the selection, several corpus entries (W-15)."""
    given: list[GivenType] = []
    subject = bindings.subject
    if subject is not None and SEGMENT_SEPARATOR in subject:
        steps = SegmentRef.parse(subject).segment_path.steps
        given.append(
            GivenType(
                types=(BaseType.SEGMENT.value,),
                segment_type=steps[-1].segment_type if steps else None,
            )
        )
    elif subject is not None:
        given.append(GivenType(types=(BaseType.DOCUMENT.value,)))
    if bindings.selection:
        given.append(GivenType(types=(BaseType.CORPUS_ENTRY.value,), many=True))
    return tuple(given)


def wiring_facts(view: PathView, *, previews: bool = False) -> WiringFacts:
    """`previews`: with each output as a person reads it at a glance (C's `ProjectedValue`,
    WD-4), for the plans a person reads; a step run needs none. Module B carries it as it is."""
    return WiringFacts(
        produced=frozenset(view.outputs),
        settled=frozenset(
            key for key, progress in view.step_progress.items() if progress.state in _SETTLED
        ),
        available=available_types(view.bindings),
        values=_given_values(view),
        handed_on=view.handed_on,
        outputs=MappingProxyType(
            {
                wire: projected_value(wire[1], output).model_dump(mode="json")
                for wire, output in view.outputs.items()
            }
            if previews
            else {}
        ),
        carried=MappingProxyType(
            {
                destination: projected_value(carried.part, carried.output).model_dump(mode="json")
                if previews
                else None
                for destination, carried in view.carried.items()
            }
        ),
    )


def _given_values(view: PathView) -> Mapping[str, JsonValue]:
    """The start's values and, over them, the values each failed step's attempt ran with,
    which its retry takes again (`PathView.retried_values`), by destination."""
    retried = {
        destination: value
        for step_key in view.step_requests
        for destination, value in as_destinations(step_key, view.retried_values(step_key)).items()
    }
    return MappingProxyType({**view.start_values, **retried}) if retried else view.start_values


def run_given_values(
    view: PathView, plan: TurnPlan, takes: frozenset[str]
) -> Mapping[str, JsonValue]:
    """The values a step run takes before its own: the start's for this step of the Thread's
    Workflow and, for a failed step's retry, the values its attempt ran with for the inputs
    in `takes`, those a run's value fills (#230 review P2-04); none for a step version run
    ad hoc."""
    if plan.step is not None or plan.step_key is None:
        return MappingProxyType({})
    retried = view.retried_values(plan.step_key)
    return {
        **at_step(view.start_values, plan.step_key),
        **{name: value for name, value in retried.items() if name in takes},
    }


def person_inputs(planner: WorkflowPlanner, view: PathView) -> PersonInputs:
    """Each step's required inputs a person still gives first (`planned_waits`)."""
    return planned_waits(planner, view)[0]


def planned_waits(planner: WorkflowPlanner, view: PathView) -> tuple[PersonInputs, frozenset[str]]:
    """What the steps wait for, as module B plans them with what has run, planned once.
    First, each step's required inputs a person still gives first (F33, point 8): neither
    the start's values, the values a run to a step sent, an output on the path, the fork
    point's included, nor one a switch carried in fills them. Then the agent and tool steps
    a required input of which only a passed-over review's hand-on fills: they do not start
    by themselves, but wait to be run as an `on_request` step does, so no work starts on a
    value nobody reviewed (#100 cut 1b, the orchestrator's decision of 19 Nov 18:23; built
    provisionally, awaiting acceptance)."""
    plans = planner.plans(_planned_facts(view))
    asks = MappingProxyType(
        {
            plan.key: frozenset(
                planned.declaration.name for planned in plan.inputs if planned.asks_person
            )
            for plan in plans
        }
    )
    handed_on = frozenset(
        plan.key
        for plan in plans
        if plan.step_kind != "human"
        and any(
            planned.source is ValueSource.HANDED_ON and planned.declaration.required
            for planned in plan.inputs
        )
    )
    return asks, handed_on


def needed_by_later_steps(planner: WorkflowPlanner, view: PathView) -> NeededSteps:
    """The later inputs only each step's output fills, as module B plans them with what has
    run (`needed_steps`): what a person may not skip (ADR-0047, D1;
    built provisionally, awaiting acceptance)."""
    return needed_steps(planner.flat, planner.plans, _planned_facts(view))


def _planned_facts(view: PathView) -> WiringFacts:
    """What has run, with the values a run to a step sent."""
    run = view.run_values
    facts = wiring_facts(view)
    return facts if run is None else with_run_values(facts, run.step_key, run.values)


def with_run_values(
    facts: WiringFacts, step_key: str | None, values: Mapping[str, JsonValue] | None
) -> WiringFacts:
    """The facts with a run's values for `step_key`'s inputs, by name, over the start's: as
    the step's run would take them (ADR-0032 D7)."""
    if step_key is None or not values:
        return facts
    return replace(
        facts, values=MappingProxyType({**facts.values, **as_destinations(step_key, values)})
    )
