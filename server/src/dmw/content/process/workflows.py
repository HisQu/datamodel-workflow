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

from pydantic import Field, model_validator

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
from dmw.content.process.vocabulary_types import DerivationSources, ProjectTypes
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import ThreadEntryRef, VersionRef


class WorkflowPurpose(StrEnum):
    """The job a shipped Workflow does, so the web app finds it without knowing its name or
    ID (ADR-0031 D3: until ADR-0032's open types are built, the library marks these
    Workflows explicitly; built provisionally, awaiting acceptance)."""

    # SEAM(types-ontology): becomes a `types` class reaching `dmwp:Workflow` (ADR-0032 D1).
    EDIT_ITEM = "edit_item"
    """"Edit an item": a person edits one item version; its review tail decides (D2)."""
    KEEP_MEMORY = "keep_memory"
    """"Keep a memory": a person keeps passages as a memory; the policy decides a review
    (D5)."""
    REVIEW_MEMORIES = "review_memories"
    """"Review memories": a person confirms or discards a proposed memory (D5)."""
    DRAFT_QUESTIONS = "draft_questions"
    """"Draft competency questions": a Thread forked at reviewed annotations drafts questions
    from those entries (D-05; built provisionally, awaiting acceptance)."""
    ACCEPT_RESULTS = "accept_results"
    """"Accept the knowledge data": curators accept or reject one result that no Workflow's
    own acceptance step decides (ADR-0026 slice 3a, D3)."""
    PRESENT_DOCUMENTS = "present_documents"
    """A project's presentation of its documents with what was added to them, as the page
    its `page` output renders; Documents shows the newest (F84 K-07). The project owns
    it; Documents owns the slot."""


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
    declared_inputs: DeclaredWorkflowInputs = None
    """The inputs it exposes, each with the step input it fills (ADR-0032 D3); `None`
    derives them on read. Its outputs are its exports."""
    purpose: WorkflowPurpose | None = Field(default=None, exclude_if=is_unset)
    """The job it does for the web app's entry points (ADR-0031 D3); `None`, left out of
    the file, for every other Workflow."""

    @model_validator(mode="after")
    def _keys_are_unique_and_bindings_point_back(self) -> Self:
        earlier: set[str] = set()
        for step in self.steps:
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
                    raise ValueError(message)
            earlier.add(step.key)
        for name, export in self.exports.items():
            if export.from_step not in earlier:
                message = f"export '{name}' reads step '{export.from_step}', which is no step"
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
