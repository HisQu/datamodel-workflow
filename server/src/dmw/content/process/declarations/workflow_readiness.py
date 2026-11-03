"""Whether a Workflow's exposed inputs have their values, and why Run is disabled (ADR-0032 D4,
D7; built provisionally, awaiting acceptance). Value sources (D4, without presets): this run's
value, else an output carried from an earlier Workflow of the Thread (F126), else the context,
else the Workflow's default, else the step's default. An input with none is missing. Reasons are
codes with the input and types they concern; the web app words them. Pure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.declarations.fitting import (
    DisabledCode,
    DisabledReason,
    PreparedInput,
    Readiness,
    filled,
    is_context_input,
    value_fits,
)
from dmw.content.process.declarations.input_types import lineages_of
from dmw.content.process.declarations.step_declarations import binding_of
from dmw.content.process.declarations.value_sources import GIVEN_SOURCES, ValueSource, default_of

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.datatypes.type_refs import GivenType
    from dmw.content.process.declarations.model import InputDeclaration, WorkflowInputDeclaration


def readiness(  # noqa: PLR0913 - the type model by keyword
    inputs: tuple[WorkflowInputDeclaration, ...],
    available: tuple[GivenType, ...],
    values: Mapping[str, JsonValue],
    step_defaults: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
    *,
    types: TypeModel,
    carried: Mapping[str, JsonValue] | None = None,
) -> Readiness:
    """Each input's value and its source, and why Run is disabled. `step_defaults` and
    `workflow_defaults`: the step's and the Workflows' default of each destination
    (`<flat step key>.<input>`) that has one, the latter from `workflow_defaults_by_destination`.
    `carried`: what an output of an earlier Workflow of the Thread gives an input, by
    destination, as far as the caller shows it (F126)."""
    prepared: list[PreparedInput] = []
    reasons = [
        DisabledReason(code=DisabledCode.UNKNOWN_INPUT, input=name, accepts=())
        for name in values
        if name not in {item.name for item in inputs}
    ]
    for declaration in inputs:
        source, value = _value_of(
            declaration,
            available,
            values,
            step_defaults,
            workflow_defaults,
            carried=carried or {},
            types=types,
        )
        _, default = default_of(
            workflow_defaults.get(declaration.destination),
            step_defaults.get(declaration.destination),
        )
        prepared.append(
            PreparedInput(
                declaration=declaration,
                source=source,
                value=value,
                default=default,
                lineages=lineages_of(declaration, types),
                binding=(
                    binding_of(declaration, types) if is_context_input(declaration, types) else None
                ),
            )
        )
        if source in GIVEN_SOURCES and not value_fits(declaration, value, types):
            reasons.append(_reason(DisabledCode.INVALID_VALUE, declaration, source))
        elif source is ValueSource.MISSING and declaration.required:
            code = (
                DisabledCode.MISSING_CONTEXT
                if is_context_input(declaration, types)
                else DisabledCode.MISSING_INPUT
            )
            reasons.append(_reason(code, declaration))
    return Readiness(inputs=tuple(prepared), reasons=tuple(reasons))


def unresolved() -> DisabledReason:
    return DisabledReason(code=DisabledCode.DOES_NOT_RESOLVE, input=None, accepts=())


def _value_of(  # noqa: PLR0913 - the type model by keyword
    declaration: WorkflowInputDeclaration,
    available: tuple[GivenType, ...],
    values: Mapping[str, JsonValue],
    step_defaults: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
    *,
    carried: Mapping[str, JsonValue],
    types: TypeModel,
) -> tuple[ValueSource, JsonValue]:
    if declaration.name in values:
        return ValueSource.RUN_VALUE, values[declaration.name]
    if declaration.destination in carried:
        return ValueSource.CARRIED_OUTPUT, carried[declaration.destination]
    if filled(available, declaration, types):
        return ValueSource.CONTEXT, None
    destination = declaration.destination
    return default_of(workflow_defaults.get(destination), step_defaults.get(destination))


def _reason(
    code: DisabledCode, declaration: InputDeclaration, source: ValueSource | None = None
) -> DisabledReason:
    return DisabledReason(
        code=code, input=declaration.name, accepts=declaration.accepts, source=source
    )
