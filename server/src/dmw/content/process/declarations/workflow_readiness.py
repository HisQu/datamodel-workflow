"""Whether a Workflow's exposed inputs have their values, and why Run is disabled (ADR-0032 D4,
D7; built provisionally, awaiting acceptance). Value sources (D4, without presets): this run's
value, else an output carried from an earlier Workflow of the Thread (F126), else the context,
else the Workflow's default, else the step's default. An input with none is missing. An input
that exposes a part read from the project through a role takes the role's order instead
(`item_read_default`; ADR-0032 amendment 2). Reasons are the step plans' (`input_reason`), so
the start and each step agree; the web app words them. Pure.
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
)
from dmw.content.process.declarations.input_sources import input_reason
from dmw.content.process.declarations.input_types import lineages_of
from dmw.content.process.declarations.item_references import takes_annotation_set
from dmw.content.process.declarations.step_declarations import binding_of
from dmw.content.process.declarations.value_sources import (
    ValueSource,
    default_of,
    item_read_default,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Set

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.datatypes.type_refs import GivenType
    from dmw.content.process.declarations.model import WorkflowInputDeclaration


def readiness(  # noqa: PLR0913 - the type model by keyword
    inputs: tuple[WorkflowInputDeclaration, ...],
    available: tuple[GivenType, ...],
    values: Mapping[str, JsonValue],
    step_defaults: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
    *,
    types: TypeModel,
    carried: Mapping[str, JsonValue] | None = None,
    item_reads: Set[str] = frozenset(),
    bound_roles: frozenset[str] | None = None,
) -> Readiness:
    """Each input's value and its source, and why Run is disabled. `step_defaults` and
    `workflow_defaults`: the step's and the Workflows' default of each destination
    (`<flat step key>.<input>`) that has one, the latter from `workflow_defaults_by_destination`.
    `carried`: what an output of an earlier Workflow of the Thread gives an input, by
    destination, as far as the caller shows it (F126). `item_reads`: the destinations that
    take a part read from the project; `bound_roles`: the roles the project assigns, as
    `WiringFacts.bound_roles`."""
    prepared: list[PreparedInput] = []
    reasons = [
        DisabledReason(code=DisabledCode.UNKNOWN_INPUT, input=name, accepts=())
        for name in values
        if name not in {item.name for item in inputs}
    ]
    for declaration in inputs:
        destination = declaration.destination
        defaulted = (
            item_read_default(
                workflow_defaults.get(destination),
                step_defaults.get(destination),
                bound_roles=bound_roles,
            )
            if destination in item_reads
            else default_of(workflow_defaults.get(destination), step_defaults.get(destination))
        )
        source, value = _value_of(
            declaration, available, values, defaulted, carried=carried or {}, types=types
        )
        prepared.append(
            PreparedInput(
                declaration=declaration,
                source=source,
                value=value,
                default=defaulted[1],
                lineages=lineages_of(declaration, types),
                takes_annotation_set=takes_annotation_set(declaration, types),
                binding=(
                    binding_of(declaration, types) if is_context_input(declaration, types) else None
                ),
            )
        )
        reason = input_reason(declaration, source, value, types, bound_roles=bound_roles)
        if reason is not None:
            reasons.append(reason)
    return Readiness(inputs=tuple(prepared), reasons=tuple(reasons))


def unresolved() -> DisabledReason:
    return DisabledReason(code=DisabledCode.DOES_NOT_RESOLVE, input=None, accepts=())


def _value_of(  # noqa: PLR0913 - one input and everything that may fill it
    declaration: WorkflowInputDeclaration,
    available: tuple[GivenType, ...],
    values: Mapping[str, JsonValue],
    defaulted: tuple[ValueSource, JsonValue],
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
    return defaulted
