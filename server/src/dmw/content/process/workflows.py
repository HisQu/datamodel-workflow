"""Workflows: an ordered structure of pinned steps and sub-workflows with their input
wiring (W-7, processes.md P-13), format `dmw-workflow/2`.

A `WorkflowStep` names a step or a sub-workflow, both pinned, and its `role`: `main` or
`input`, which the view uses and the runner ignores. A Workflow `exports` named parts of
its steps, so a parent binds a sub-workflow's export like a step's part. `dmw-workflow/1`
files are read as `/2`: every step `main`, no exports.

A sequence now; a later `graph` structure adds edges and conditions without changing
the step format. Rules within one Workflow are checked here; whether a bound part's kind
fits its slot needs the pinned items and is checked in `definition_checks.py`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final, Literal, Self

from pydantic import Field, ValidationError, model_validator
from pydantic_core import InitErrorDetails

from dmw.content.process.declarations.model import DeclaredWorkflowInputs
from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
    ThreadEntryRefText,
    VersionRefText,
    is_unset,
)
from dmw.content.process.lifecycle import OptionalLifecycle
from dmw.content.process.translations import Translations
from dmw.content.process.vocabulary_types import DerivationSources, KindOf, ProjectTypes
from dmw.content.process.work_areas import WorkArea
from dmw.content.process.workflow_outcomes import MAXIMUM_OUTCOME_CONDITIONS, OutcomeCondition
from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import ThreadEntryRef, VersionRef

MAXIMUM_STEPS_OF_ANY_WORKFLOW: Final = 1000
"""A schema bound; `content.maximum_workflow_steps` is the configured one."""
MAXIMUM_EXPORTS: Final = 50
FORK_POINT_STEP: Final = "@fork_point"
"""The source of an input bound to the output the Thread was forked at (W-11): the
structured result of the fork's parent entry, whichever step and Workflow made it. A
correction Workflow binds its review step to it, so a fork at an already reviewed or
corrected result reviews that result, not an earlier one of the same step key."""


class StepStart(StrEnum):
    AUTOMATIC = "automatic"
    """The runner starts it as soon as the previous step is done."""
    ON_REQUEST = "on_request"
    """It waits until a participant starts it."""


class WorkflowRole(StrEnum):
    MAIN = "main"
    """Part of the main pipeline, shown in its row."""
    INPUT = "input"
    """Prepares an input of the main pipeline; collapsed in the view by default."""


class SequenceStructure(DefinitionModel):
    kind: Literal["sequence"]


class InputBinding(DefinitionModel):
    from_step: KeyName | Literal["@fork_point"]
    """An earlier step's key, or `@fork_point` (`FORK_POINT_STEP`)."""
    part: KeyName
    """A part of that step (W-6, a tool output's name), or an export of that
    sub-workflow."""


class StepUse(DefinitionModel):
    """Runs one step version."""

    key: KeyName
    step: VersionRefText
    """The step version, pinned (W-5)."""
    role: WorkflowRole
    start: StepStart
    """Required, no default: whether a step may spend money unasked is the author's choice."""
    input_bindings: dict[KeyName, InputBinding]


class SubWorkflowUse(DefinitionModel):
    """Runs every step of a pinned Workflow version, in its place. Its steps take their
    inputs from their own selectors and bindings; its exports are its parts here."""

    key: KeyName
    workflow: VersionRefText
    """The Workflow version, pinned (W-5)."""
    role: WorkflowRole


type WorkflowStep = StepUse | SubWorkflowUse
"""Told apart by `step` or `workflow`."""


class WorkflowContent(DefinitionModel):
    kind: Literal["workflow"]
    name: ItemName
    description: DefinitionText
    structure: SequenceStructure
    steps: tuple[WorkflowStep, ...] = Field(min_length=1, max_length=MAXIMUM_STEPS_OF_ANY_WORKFLOW)
    exports: dict[KeyName, InputBinding] = Field(max_length=MAXIMUM_EXPORTS)
    """Name → a part of one of its steps, which a parent Workflow can bind."""
    derived_from: ThreadEntryRefText | DerivationSources | None
    """The Thread entry "save as Workflow" set (W-12), or a list of exact Workflow
    versions this one varies and Thread entries (P-16, P-18)."""
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    types: ProjectTypes = None
    """Classes of the project's vocabulary this Workflow is (processes.md P-18)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (P-19); `None` for none."""
    declared_inputs: DeclaredWorkflowInputs = None
    """The inputs it exposes, each with the step input it fills (ADR-0032 D3); `None`
    derives them on read. Its outputs are its exports."""
    purpose: WorkflowPurpose | None = Field(default=None, exclude_if=is_unset)
    """The job it does for the web app's entry points (ADR-0031 D3); `None`, left out of
    the file, for every other Workflow."""
    theme: WorkArea | None = Field(default=None, exclude_if=is_unset)
    """What it is for: the work area it serves, by which every Workflow list groups it
    (processes.md P-20, F123); `None`, left out of the file, for none."""
    translations: Translations = None
    """Its name and description in more languages, by language (processes.md P-21)."""
    outcome_conditions: tuple[OutcomeCondition, ...] | None = Field(
        default=None, min_length=1, max_length=MAXIMUM_OUTCOME_CONDITIONS, exclude_if=is_unset
    )
    """What a run must show to have done what the Workflow promises (W-22): every condition
    met. `None`, left out of the file, declares none: a run then shows its completion only."""
    proven: bool | None = Field(default=None, exclude_if=is_unset)
    """Whether it is proven working (WI-2.7); `None`, left out of the file, while nobody has
    said. A Run of one not yet proven (`False`) starts with "Stop before agent steps" on (O4 of
    the workflow design proposal, section 0.8; built provisionally, awaiting acceptance)."""

    @model_validator(mode="after")
    def _keys_are_unique_and_bindings_point_back(self) -> Self:
        earlier: set[str] = set()
        for index, step in enumerate(self.steps):
            if step.key in earlier:
                message = f"step key '{step.key}' is used twice"
                raise ValueError(message)
            bindings = step.input_bindings if isinstance(step, StepUse) else {}
            for slot, binding in bindings.items():
                if binding.from_step not in earlier and binding.from_step != FORK_POINT_STEP:
                    message = (
                        f"step '{step.key}' binds input '{slot}' to '{binding.from_step}', "
                        "which is not an earlier step"
                    )
                    # At the binding, so an editor marks the step that holds it (AU-6).
                    details = InitErrorDetails(
                        type="value_error",
                        loc=("steps", index, "input_bindings", slot),
                        input=binding.from_step,
                        ctx={"error": ValueError(message)},
                    )
                    raise ValidationError.from_exception_data(type(self).__name__, [details])
            earlier.add(step.key)
        for name, export in self.exports.items():
            if export.from_step not in earlier:
                message = f"export '{name}' reads step '{export.from_step}', which is no step"
                raise ValueError(message)
        steps = {step.key for step in self.steps if isinstance(step, StepUse)}
        for condition in self.outcome_conditions or ():
            if condition.step not in steps:
                message = f"an outcome condition reads '{condition.step}', which is no step"
                raise ValueError(message)
        return self

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.WORKFLOW

    @property
    def derivation_sources(self) -> tuple[str, ...]:
        """`derived_from` as a list, whichever form the file has."""
        if self.derived_from is None:
            return ()
        if isinstance(self.derived_from, str):
            return (self.derived_from,)
        return self.derived_from

    @property
    def derived_from_workflows(self) -> tuple[VersionRef, ...]:
        """The exact Workflow versions it varies (P-16)."""
        return tuple(
            VersionRef.parse(source) for source in self.derivation_sources if "@" in source
        )

    @property
    def derived_from_thread_entries(self) -> tuple[ThreadEntryRef, ...]:
        return tuple(
            ThreadEntryRef.parse(source) for source in self.derivation_sources if "@" not in source
        )
