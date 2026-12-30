"""The inputs a Workflow made from finished steps leaves open (reviews.md R-8): which of a step's
inputs a person can be asked for, and the Workflow that asks for them (W-7). Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.declarations.model import MAXIMUM_DECLARED_INPUTS
from dmw.content.process.declarations.part_inputs import ranking_input
from dmw.content.process.step_responses import ReleasePartResponse, ReviewResponse
from dmw.content.process.steps import AgentStepDefinition, HumanStepDefinition
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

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
