"""Frozen recipes, step inputs, results and resumable run state."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, JsonValue

from datamodel_workflow.core.completion import CallRecord
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.completion import SamplingSettings
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel.validation.check_outcome import CheckEvidence
from datamodel_workflow.steps.models import HumanInput, StepResult
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.generation.context import (
    CompletionSelection,
    GenerationTurn,
    Message,
    Usage,
    WorkflowContextChoice,
)
from datamodel_workflow.core.limits import OutputChoice, RunLimits
from datamodel_workflow.corpus.applicability import RecipeApplicability
from datamodel_workflow.generation.prompts import (
    PromptMessage,
    PromptSource,
    ResolvedPromptBlock,
)
from datamodel_workflow.knowledge.examples import ExampleSlot
from datamodel_workflow.knowledge.selection import OntologyPartReference

SlotId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]


class AutomationPolicy(FrozenModel):
    automatic_acceptance: bool = False
    human_steps: tuple[str, ...] = ()


class RecipeStep(FrozenModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    kind: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    inputs: dict[str, str] = Field(default_factory=dict)
    messages: tuple[PromptMessage, ...] = ()
    feedback: tuple[PromptMessage, ...] = ()
    finish: tuple[PromptMessage, ...] = ()
    tools: tuple[str, ...] = ()
    example_slots: dict[SlotId, ExampleSlot] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    ontology_parts: dict[SlotId, OntologyPartReference] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )


class Recipe(FrozenModel):
    id: str
    source: PromptSource
    steps: tuple[RecipeStep, ...] = Field(min_length=1)
    blocks: dict[str, str] = Field(default_factory=dict)
    block_sources: tuple[ResolvedPromptBlock, ...] = ()
    external_inputs: dict[str, str] = Field(default_factory=dict)
    materials: dict[str, DocumentRef] = Field(default_factory=dict)
    automation: AutomationPolicy = Field(default_factory=AutomationPolicy)
    applicability: RecipeApplicability | None = None


class PrepareCommand(FrozenModel):
    context_reference: ArtifactRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    recipe_id: str
    selection: CompletionSelection | None = None
    document_ids: tuple[str, ...] = ()
    intent: str | None = None
    recipe_source: PromptSource | None = None
    recipe: Recipe | None = None
    input_references: dict[str, ArtifactRef] = Field(default_factory=dict)
    bound_inputs: dict[str, StepResult] = Field(default_factory=dict)
    document_bound_inputs: dict[str, dict[str, StepResult]] = Field(
        default_factory=dict
    )
    automation: AutomationPolicy | None = None
    output_choice: OutputChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    expected_prepared_sha256: str | None = None
    temperature: float | None = None


class PreparedStep(RecipeStep):
    context: dict[str, JsonValue] = Field(default_factory=dict)


class ProjectConfigurationRef(FrozenModel):
    project_id: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    revision: int = Field(ge=0)


class PreparedRun(FrozenModel):
    context_reference: ArtifactRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    context_choice: WorkflowContextChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    project_configuration: ProjectConfigurationRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    run_id: str
    scope: ThreadScope
    recipe: Recipe
    recipe_sha256: str
    snapshot: DatamodelSnapshotRef
    documents: tuple[SourceDocument, ...]
    steps: tuple[PreparedStep, ...]
    bound_inputs: dict[str, StepResult] = Field(default_factory=dict)
    selection: CompletionSelection | None
    limits: RunLimits
    automation: AutomationPolicy
    input_sha256: str
    temperature: float | None = None


class SoftwareRevision(FrozenModel):
    """The DMW build that executed a step, observed once per process."""

    identity_schema: Literal[1] = 1
    version: str | None = None
    revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    modified: bool | None = None


class Checkpoint(FrozenModel):
    run_id: str
    input_sha256: str
    ordinal: int = Field(ge=0)
    step_id: str
    result: StepResult | None
    report: StageReport
    check_evidence: CheckEvidence | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    actor_id: str
    actor_mode: Literal["person", "software"]
    action: HumanInput | None = None
    created_at: str
    turns: tuple[GenerationTurn, ...] = ()
    transcript: tuple[Message, ...] = ()
    usage_by_call: tuple[Usage, ...] = ()
    sampling_by_call: tuple[SamplingSettings | None, ...] = ()
    calls: tuple[CallRecord, ...] = ()
    software: SoftwareRevision | None = None
    calls_used: int = Field(ge=0)
    estimated_tokens_used: int = Field(ge=0)
    elapsed_seconds: float = Field(ge=0)


class RecordedRun(FrozenModel):
    """Frozen preparation and saved checkpoints; no claim of uncheckpointed usage."""

    prepared: PreparedRun
    checkpoints: tuple[Checkpoint, ...]


class RunResult(FrozenModel):
    run_id: str
    status: Literal["complete", "paused", "invalid"]
    checkpoints: tuple[Checkpoint, ...]
    pending_step_id: str | None = None
