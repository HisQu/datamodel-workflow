"""Workflows: an ordered structure of pinned steps with their input wiring (W-7).

A sequence now; a later `graph` structure adds edges and conditions without changing
the step format. Rules within one Workflow are checked here; whether a bound part's kind
fits its slot needs the pinned steps and is checked in `definition_checks.py`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final, Literal, Self

from pydantic import Field, model_validator

from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
    ThreadEntryRefText,
    VersionRefText,
)
from dmw.content.process.steps import OutputPartName
from dmw.content.project.item_kinds import ProjectItemKind

MAXIMUM_STEPS_OF_ANY_WORKFLOW: Final = 1000
"""A schema bound; `content.maximum_workflow_steps` is the configured one."""


class StepStart(StrEnum):
    AUTOMATIC = "automatic"
    """The runner starts it as soon as the previous step is done."""
    ON_REQUEST = "on_request"
    """It waits until a participant starts it."""


class SequenceStructure(DefinitionModel):
    kind: Literal["sequence"]


class InputBinding(DefinitionModel):
    from_step: KeyName
    part: OutputPartName


class WorkflowStep(DefinitionModel):
    key: KeyName
    step: VersionRefText
    """The step version, pinned (W-5)."""
    start: StepStart
    """Required, no default: whether a step may spend money unasked is the author's choice."""
    input_bindings: dict[KeyName, InputBinding]


class WorkflowContent(DefinitionModel):
    kind: Literal["workflow"]
    name: ItemName
    description: DefinitionText
    structure: SequenceStructure
    steps: tuple[WorkflowStep, ...] = Field(min_length=1, max_length=MAXIMUM_STEPS_OF_ANY_WORKFLOW)
    derived_from: ThreadEntryRefText | None
    """Set by "save as Workflow" (W-12)."""

    @model_validator(mode="after")
    def _keys_are_unique_and_bindings_point_back(self) -> Self:
        earlier: set[str] = set()
        for step in self.steps:
            if step.key in earlier:
                message = f"step key '{step.key}' is used twice"
                raise ValueError(message)
            for slot, binding in step.input_bindings.items():
                if binding.from_step not in earlier:
                    message = (
                        f"step '{step.key}' binds input '{slot}' to '{binding.from_step}', "
                        "which is not an earlier step"
                    )
                    raise ValueError(message)
            earlier.add(step.key)
        return self

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.WORKFLOW
