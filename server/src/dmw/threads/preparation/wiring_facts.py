"""What a Thread tells module B about its Workflow's steps (ADR-0032 D7; Johannes, 27 Oct,
point 8; built provisionally, awaiting acceptance): what its bindings are, which step
parts have an output and a preview of each (F56: what has a value is shown), which steps
settled, the start's values, and the outputs a switch carried into its inputs (F126).
Module B decides from
these where each input's value comes from and what each step waits for
(`input_sources.py`); nothing here decides that. Pure.
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import BaseType, GivenType, WiringFacts, as_destinations
from dmw.kernel.refs import SEGMENT_SEPARATOR, SegmentRef
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.preparation.rendering import structured_output_text

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.public.process import WorkflowPlanner
    from dmw.threads.domain.path_types import PartOutput, PathView, PersonInputs
    from dmw.threads.domain.settings import ThreadBindings

_SETTLED = frozenset({StepProgressState.DONE, StepProgressState.SKIPPED})
PREVIEW_CHARACTERS: Final = 1200
"""How much of an earlier step's output a wired input shows; the log holds all of it."""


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
    """`previews`: with a preview of each output, for the plans a person reads; a step run
    needs none."""
    return WiringFacts(
        produced=frozenset(view.outputs),
        settled=frozenset(
            key for key, progress in view.step_progress.items() if progress.state in _SETTLED
        ),
        available=available_types(view.bindings),
        values=view.start_values,
        outputs=MappingProxyType(
            {wire: output_preview(output) for wire, output in view.outputs.items()}
            if previews
            else {}
        ),
        carried=MappingProxyType(
            {
                destination: output_preview(carried.output) if previews else None
                for destination, carried in view.carried.items()
            }
        ),
    )


def output_preview(output: PartOutput) -> str:
    """What an output gave, as far as a person reads it before opening its entry."""
    text = (
        structured_output_text(output.structured)
        if output.structured is not None
        else output.text or ""
    )
    return text if len(text) <= PREVIEW_CHARACTERS else f"{text[:PREVIEW_CHARACTERS]}…"


def person_inputs(planner: WorkflowPlanner, view: PathView) -> PersonInputs:
    """Each step's required inputs a person still gives first, as module B plans them with
    what has run (F33, point 8): neither the start's values, the values a run to a step sent,
    an output on the path, the fork point's included, nor one a switch carried in fills
    them."""
    run = view.run_values
    facts = wiring_facts(view)
    if run is not None:
        facts = with_run_values(facts, run.step_key, run.values)
    return MappingProxyType(
        {
            plan.key: frozenset(
                planned.declaration.name for planned in plan.inputs if planned.asks_person
            )
            for plan in planner.plans(facts)
        }
    )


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
