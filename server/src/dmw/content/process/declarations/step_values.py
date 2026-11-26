"""A step run's input values, checked and resolved by the rules of `input_sources.py`
(ADR-0032 D4; built provisionally, awaiting acceptance): what a turn's preparation reads.
Pure."""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.fitting import (
    DisabledCode,
    DisabledReason,
)
from dmw.content.process.declarations.input_sources import NOTHING_RAN, plan_step
from dmw.content.process.declarations.item_references import as_picked
from dmw.content.process.declarations.step_declarations import (
    InputTarget,
    input_target,
    takes_run_value,
)
from dmw.content.process.declarations.value_sources import GIVEN_SOURCES, default_of
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.declarations.input_sources import Wire, WiringFacts
    from dmw.content.process.declarations.model import InputDeclaration
    from dmw.content.process.declarations.value_sources import ValueSource
    from dmw.content.process.steps import StepDefinition

_FILLED: Final[tuple[str, str]] = ("", "")
"""The wire of a slot a picked entry fills."""
_NO_WIRES: Final[Mapping[str, tuple[str, str]]] = MappingProxyType({})


@dataclass(frozen=True, slots=True)
class StepValues:
    """A step run's input values, checked and resolved."""

    values: Mapping[str, JsonValue]
    """Each slot or tool parameter a value fills: this run's value, else, unless an entry
    or a wire fills it, the Workflow's default, else the step's."""
    sources: Mapping[str, ValueSource]
    """Where each of `values` came from."""
    problems: tuple[DisabledReason, ...]


def step_values(  # noqa: PLR0913 - the step and its values, then what fills the rest by keyword
    definition: StepDefinition,
    inputs: tuple[InputDeclaration, ...],
    values: Mapping[str, JsonValue],
    *,
    workflow_defaults: Mapping[str, JsonValue],
    wires: Mapping[str, Wire] = _NO_WIRES,
    facts: WiringFacts = NOTHING_RAN,
    entries: frozenset[str] = frozenset(),
    types: TypeModel,
) -> StepValues:
    """A step run's values against the step's declared inputs, by `plan_step`'s rules.
    Problems: a value for no input or for one no value fills, a value that does not fit,
    whether this run's or a default (`source` names which), and a required slot or
    parameter nothing fills. `workflow_defaults`: the Workflow's default of each of this
    step's inputs (`workflow_defaults_at`). `wires` and `facts`: the step's wires and what
    has run, so a wired slot takes the output, waits while its step has not run (no value,
    no problem: reading it finds no output yet), and takes its default once its step ran
    and gave nothing. `entries`: the slots a picked entry fills; `types`, the closure's type
    model. Bindings are the selectors' to read, so they are left out."""
    declared = {item.name: item for item in inputs}
    problems: list[DisabledReason] = []
    for name in values:
        declaration = declared.get(name)
        if declaration is None:
            problems.append(DisabledReason(DisabledCode.UNKNOWN_INPUT, name, ()))
        elif not takes_run_value(definition, declaration, types):
            problems.append(
                DisabledReason(DisabledCode.NOT_A_VALUE_INPUT, name, declaration.accepts)
            )
    plan = plan_step(
        "",
        definition,
        tuple(
            item
            for item in inputs
            if input_target(definition, item, types) is not InputTarget.BINDING
        ),
        wires=MappingProxyType({**wires, **dict.fromkeys(entries, _FILLED)}),
        facts=replace(facts, produced=facts.produced | {_FILLED}),
        values=MappingProxyType(
            {name: value for name, value in values.items() if name in declared}
        ),
        workflow_defaults=workflow_defaults,
        types=types,
    )
    given = [item for item in plan.inputs if item.source in GIVEN_SOURCES]
    return StepValues(
        values=MappingProxyType({item.declaration.name: item.value for item in given}),
        sources=MappingProxyType({item.declaration.name: item.source for item in given}),
        problems=(*problems, *plan.reasons),
    )


def as_given(  # noqa: PLR0913 - the input and its value, then what it takes otherwise
    definition: StepDefinition,
    declaration: InputDeclaration,
    value: JsonValue,
    *,
    earlier: Mapping[str, JsonValue],
    workflow_default: JsonValue,
    types: TypeModel,
) -> JsonValue | None:
    """A value a step run took for an input, as a person gives it for a run of the step
    again: an item the server read in, as the reference it names (`as_picked`). `None` where
    no run's value fills the input, or where the value is what the input takes without it:
    a value given earlier (`earlier`, by input name: the start's), else its default."""
    if not takes_run_value(definition, declaration, types):
        return None
    given = as_picked(declaration, value, types)
    otherwise = (
        earlier[declaration.name]
        if declaration.name in earlier
        else default_of(workflow_default, declaration.default)[1]
    )
    # As JSON, so `false` is not `0` (review round 2, S6).
    same = compact_json_text(given, sort_keys=True) == compact_json_text(otherwise, sort_keys=True)
    return None if same else given
