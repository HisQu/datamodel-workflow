"""What a Thread tells module B about its Workflow's steps (ADR-0032 D7; Johannes, 27 Oct,
point 8; built provisionally, awaiting acceptance): what its bindings are, which step
parts have an output and a preview of each (F56: what has a value is shown), which steps
settled, the start's values with a failed step's retry's over them (`retry_basis`), and the
outputs a switch carried into its inputs (F126).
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
    needed_steps,
)
from dmw.kernel.json_forms import jcs_digest
from dmw.kernel.refs import SEGMENT_SEPARATOR, SegmentRef
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.projected_values import projected_value

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.public.process import WorkflowPlanner
    from dmw.threads.domain.path_types import PathView, PersonInputs
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.preparation.retry_basis import RetriedValues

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


def wiring_facts(view: PathView, retried: RetriedValues, *, previews: bool = False) -> WiringFacts:
    """`retried`: each failed step's values its Try again runs with, over the start's.
    `previews`: with each output as a person reads it at a glance (C's `ProjectedValue`,
    WD-4), for the plans a person reads; a step run needs none. Module B carries it as it is."""
    return WiringFacts(
        produced=frozenset(view.outputs),
        settled=frozenset(
            key for key, progress in view.step_progress.items() if progress.state in _SETTLED
        ),
        available=available_types(view.bindings),
        values=MappingProxyType(
            {
                **view.start_values,
                **{
                    destination: value
                    for key, values in retried.items()
                    for destination, value in as_destinations(key, values).items()
                },
            }
        ),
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


def plan_revision(view: PathView, retried: RetriedValues) -> str:
    """What the step plans a person reads are made of (`ThreadReads.step_plans`), as one
    digest: the bindings, the Workflow, each step's route (`step_route`), the start's and the
    retries' values, which entry holds each output and carried input (an entry never
    changes), which steps settled, and the hand-ons. Equal revisions, equal plans: the Run
    page reads the plans again only when it moves (M4 P3). Pure."""
    outputs: dict[str, JsonValue] = {
        _wire_key(wire): output.entry for wire, output in view.outputs.items()
    }
    carried: dict[str, JsonValue] = {
        destination: [found.workflow, found.output.entry]
        for destination, found in view.carried.items()
    }
    settled: dict[str, JsonValue] = {
        key: True for key, progress in view.step_progress.items() if progress.state in _SETTLED
    }
    handed_on: dict[str, JsonValue] = {
        _wire_key(result): _wire_key(part) for result, part in view.handed_on.items()
    }
    return jcs_digest(
        {
            "bindings": view.bindings.model_dump(mode="json"),
            "workflow": view.workflow,
            "routes": view.settings.model_dump(mode="json", include={"route", "step_routes"}),
            "values": dict(view.start_values),
            "retried": {key: dict(values) for key, values in retried.items()},
            "outputs": outputs,
            "carried": carried,
            "settled": settled,
            "handed_on": handed_on,
        }
    )


def _wire_key(wire: tuple[str, str]) -> str:
    """A step part as one key: its step and part, which hold no tab."""
    return "\t".join(wire)


def person_inputs(planner: WorkflowPlanner, view: PathView, retried: RetriedValues) -> PersonInputs:
    """Each step's required inputs a person still gives first (`planned_waits`)."""
    return planned_waits(planner, view, retried)[0]


def planned_waits(
    planner: WorkflowPlanner, view: PathView, retried: RetriedValues
) -> tuple[PersonInputs, frozenset[str]]:
    """What the steps wait for, as module B plans them with what has run, planned once.
    First, each step's required inputs a person still gives first (F33, point 8): neither
    the start's values, the values a run to a step sent, an output on the path, the fork
    point's included, one a switch carried in, nor a failed attempt's value fills them. Then
    the agent and tool steps a required input of which only a passed-over review's hand-on
    fills: they do not start by themselves, but wait to be run as an `on_request` step does,
    so no work starts on a value nobody reviewed (#100 cut 1b, the orchestrator's decision
    of 19 Nov 18:23; built provisionally, awaiting acceptance)."""
    plans = planner.plans(_planned_facts(view, retried))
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


def needed_by_later_steps(
    planner: WorkflowPlanner, view: PathView, retried: RetriedValues
) -> NeededSteps:
    """The later inputs only each step's output fills, as module B plans them with what has
    run (`needed_steps`): what a person may not skip (ADR-0047, D1;
    built provisionally, awaiting acceptance)."""
    return needed_steps(planner.flat, planner.plans, _planned_facts(view, retried))


def _planned_facts(view: PathView, retried: RetriedValues) -> WiringFacts:
    """What has run, with the values a run to a step sent."""
    run = view.run_values
    facts = wiring_facts(view, retried)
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
