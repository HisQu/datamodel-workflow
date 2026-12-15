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
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import AfterValidator, Field, ValidationError, model_validator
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
from dmw.content.process.steps import reads_source_version
from dmw.content.process.translations import Translations
from dmw.content.process.vocabulary_types import DerivationSources, KindOf, ProjectTypes, TypeIri
from dmw.content.process.work_areas import WorkArea
from dmw.content.process.workflow_outcomes import (
    MAXIMUM_OUTCOME_CONDITIONS,
    ChoiceMade,
    OutcomeCondition,
)
from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import ThreadEntryRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.process.steps import StepDefinition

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


MAXIMUM_ACCEPTED_CLASSES: Final = 10

WiredInputs = Annotated[
    Annotated[dict[KeyName, InputBinding], Field(min_length=1)] | None,
    Field(exclude_if=is_unset),
]
"""Inputs of a part, by name, wired from steps of the Workflow that holds them, which fill
only what the part leaves open (ADR-0043 D2, B-4 to B-7). `None` is left out of the file."""


class DefinitionBinding(DefinitionModel):
    """What fills one abstract step of a nested Workflow (ADR-0043 D2)."""

    definition: VersionRefText
    """The exact step or Workflow version that fills it (W-5)."""
    input_bindings: WiredInputs = None
    """Slots of the bound step, or stored declared inputs of the bound Workflow, that the
    abstract step leaves unwired, wired from this Workflow's steps before the use."""


DefinitionBindings = Annotated[
    Annotated[dict[KeyName, DefinitionBinding], Field(min_length=1)] | None,
    Field(exclude_if=is_unset),
]
"""A use's `definitions`, by the nested version's abstract step key; `None` is left out."""


class SubWorkflowUse(DefinitionModel):
    """Runs every step of a pinned Workflow version, in its place. Its steps take their
    inputs from their own selectors and bindings, and from what this Workflow wires into its
    stored declared inputs; its exports are its parts here."""

    key: KeyName
    workflow: VersionRefText
    """The Workflow version, pinned (W-5)."""
    role: WorkflowRole
    input_bindings: WiredInputs = None
    """The nested Workflow's stored declared inputs, by name, wired from this Workflow's
    steps before the use (ADR-0043 D3)."""
    definitions: DefinitionBindings = None
    """The nested Workflow's abstract steps, by key, and what fills each (ADR-0043 D2)."""


def _distinct_classes(classes: tuple[str, ...]) -> tuple[str, ...]:
    if len(set(classes)) != len(classes):
        message = "a class is listed twice"
        raise ValueError(message)
    return classes


DefinitionClasses = Annotated[
    tuple[TypeIri, ...],
    Field(min_length=1, max_length=MAXIMUM_ACCEPTED_CLASSES),
    AfterValidator(_distinct_classes),
]
"""Classes of the pinned closure, each reaching `dmwp:StepDefinition` or `dmwp:Workflow`."""


class AbstractStepUse(DefinitionModel):
    """A place in this Workflow whose definition the Workflow that nests it binds (ADR-0043
    E1, D1)."""

    key: KeyName
    accepts: DefinitionClasses
    """A bound version must be of one of these classes: its kind's class or its P-18 types."""
    required: bool
    """An optional one may stay unbound: then it is absent from the flat plan (D5)."""
    role: WorkflowRole
    start: StepStart
    """Used when a step is bound; a bound Workflow's steps start as they say."""
    input_bindings: dict[KeyName, InputBinding]
    """Inputs of the bound definition this Workflow wires (D2, B-4)."""
    label: ItemName
    description: DefinitionText
    """What the bound definition does here ("Produce the result")."""


type WorkflowStep = StepUse | SubWorkflowUse | AbstractStepUse
"""Told apart by `step`, `workflow` or `accepts`."""


def placed_version(use: WorkflowStep) -> str | None:
    """The exact version a placement runs itself: its step or its Workflow; `None` for an
    abstract step, which the Workflow nesting it binds."""
    match use:
        case StepUse():
            return use.step
        case SubWorkflowUse():
            return use.workflow
        case AbstractStepUse():
            return None


def pinned_versions(use: WorkflowStep) -> tuple[str, ...]:
    """Every exact version a placement pins: its own, and what a sub-workflow use's bindings
    fill its abstract steps with (ADR-0043 D2)."""
    own = placed_version(use)
    bound = (
        tuple(binding.definition for binding in (use.definitions or {}).values())
        if isinstance(use, SubWorkflowUse)
        else ()
    )
    return (*((own,) if own is not None else ()), *bound)


def wired_inputs(use: WorkflowStep) -> tuple[tuple[tuple[str | int, ...], str, InputBinding], ...]:
    """Every wire a placement holds, with where in the step entry it is written: its own
    `input_bindings`, then each definition binding's, by abstract step key."""
    own = tuple(
        (("input_bindings", name), name, binding)
        for name, binding in (use.input_bindings or {}).items()
    )
    if not isinstance(use, SubWorkflowUse):
        return own
    return own + tuple(
        (("definitions", key, "input_bindings", name), name, binding)
        for key, bound in (use.definitions or {}).items()
        for name, binding in (bound.input_bindings or {}).items()
    )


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
            for location, slot, binding in wired_inputs(step):
                if binding.from_step not in earlier and binding.from_step != FORK_POINT_STEP:
                    message = (
                        f"step '{step.key}' binds input '{slot}' to '{binding.from_step}', "
                        "which is not an earlier step"
                    )
                    # At the binding, so an editor marks the step that holds it (AU-6).
                    details = InitErrorDetails(
                        type="value_error",
                        loc=("steps", index, *location),
                        input=binding.from_step,
                        ctx={"error": ValueError(message)},
                    )
                    raise ValidationError.from_exception_data(type(self).__name__, [details])
            earlier.add(step.key)
        for name, export in self.exports.items():
            if export.from_step not in earlier:
                message = f"export '{name}' reads step '{export.from_step}', which is no step"
                raise ValueError(message)
        self._outcomes_read_concrete_placements()
        return self

    def _outcomes_read_concrete_placements(self) -> None:
        """An outcome reads a placed step or a sub-workflow use's export (ADR-0043 D7); a
        choice of a sub-workflow names the export holding it, a step's is its own."""
        uses = {step.key: step for step in self.steps if isinstance(step, StepUse | SubWorkflowUse)}
        for condition in self.outcome_conditions or ():
            use = uses.get(condition.step)
            if use is None:
                message = f"an outcome condition reads '{condition.step}', which is no step"
                raise ValueError(message)
            if isinstance(condition, ChoiceMade) and (condition.part is None) is isinstance(
                use, SubWorkflowUse
            ):
                message = (
                    f"a choice of sub-workflow '{condition.step}' names the export holding it"
                    if condition.part is None
                    else f"a choice of step '{condition.step}' names no part"
                )
                raise ValueError(message)

    @property
    def is_abstract(self) -> bool:
        """It places a required abstract step of its own, so it never starts a Run; a
        Workflow that nests it binds that step (ADR-0043 D1)."""
        return any(isinstance(step, AbstractStepUse) and step.required for step in self.steps)

    def starts_from_an_upload(self, definitions: Iterable[StepDefinition]) -> bool:
        """An upload can start it: one of its steps (`definitions`, flattened) reads the bound
        source version (content.md D-18), and it declares no required input, which an upload,
        bringing nothing but its files, could not give (the orchestrator, 14 Dec)."""
        if any(declared.required for declared in self.declared_inputs or ()):
            return False
        return any(reads_source_version(definition) for definition in definitions)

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
