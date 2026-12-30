"""The inputs a Workflow made from finished steps leaves open (reviews.md R-8): which of a step's
inputs a person can be asked for, which value a run gave may be a default there, and the Workflow
that asks for them (W-7). Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.declarations.model import MAXIMUM_DECLARED_INPUTS
from dmw.content.process.declarations.part_inputs import ranking_input
from dmw.content.process.declarations.step_declarations import InputTarget, input_target
from dmw.content.process.declarations.value_types import fits_type, scalar_parameter
from dmw.content.process.step_responses import ReleasePartResponse, ReviewResponse
from dmw.content.process.steps import AgentStepDefinition, HumanStepDefinition
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.declarations.input_sources import PlannedInput
    from dmw.content.process.declarations.model import WorkflowInputDeclaration
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.workflows import WorkflowContent


def needs_entry(definition: StepDefinition, planned: PlannedInput) -> bool:
    """Only an earlier step's output fills this slot, so asking a person for it helps nobody: no
    value can fill it, a review decides it, a part of a release continues it, or a selector
    ranks its examples by it, whatever else reads it."""
    if not planned.takes_output:
        return False
    name = planned.declaration.name
    if isinstance(definition, HumanStepDefinition):
        response = definition.response
        return isinstance(response, ReviewResponse | ReleasePartResponse) and response.input == name
    return not planned.takes_value or (
        isinstance(definition, AgentStepDefinition)
        and any(ranking_input(source) == name for source in definition.placeholders.values())
    )


def may_keep(
    definition: StepDefinition, planned: PlannedInput, value: JsonValue, types: TypeModel
) -> bool:
    """Whether a value a run gave may be the Workflow's default of this input (PRV-198): one text,
    choice, number, yes or no that fits a slot or a tool's parameter as the step declares it now.
    Never of a required slot its step declares optional without a default: no list asks for that
    one, so a save that leaves it open is refused, which a stored default would hide."""
    declaration = planned.declaration
    target = input_target(definition, declaration, types)
    if target not in {InputTarget.SLOT, InputTarget.PARAMETER} or needs_entry(definition, planned):
        return False
    slot = definition.slots().get(declaration.name)
    unasked = not declaration.required and declaration.default is None
    if slot is not None and slot.required and unasked:
        return False
    return any(
        not reference.many
        and (base := types.base_of(reference.type)) is not None
        and scalar_parameter(declaration, base) is not None
        and fits_type(reference, declaration, value, types)
        for reference in declaration.accepts
    )


def asking_for(
    workflow: WorkflowContent, inputs: Sequence[WorkflowInputDeclaration]
) -> WorkflowContent:
    """`workflow` storing `inputs`; `INVALID_VALUE` where they are more than one may declare."""
    if len(inputs) > MAXIMUM_DECLARED_INPUTS:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The Workflow would ask for {len(inputs)} inputs; it can ask for at most "
            f"{MAXIMUM_DECLARED_INPUTS}.",
            details={"field": "steps", "rule": "too_many_inputs"},
        )
    return workflow.model_copy(update={"declared_inputs": tuple(inputs)})
