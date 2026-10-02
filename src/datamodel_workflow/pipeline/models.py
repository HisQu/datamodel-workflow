"""Frozen recipes, step inputs, results and resumable run state."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, JsonValue

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.generation.context import (
    CompletionSelection,
    GenerationTurn,
    Message,
    Usage,
)
from datamodel_workflow.generation.limits import RunLimits
from datamodel_workflow.generation.applicability import RecipeApplicability
from datamodel_workflow.generation.prompts import (
    PromptMessage,
    PromptSource,
    ResolvedPromptBlock,
)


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


class StepResult(FrozenModel):
    reference: ArtifactRef
    payload: dict[str, JsonValue]
    report: StageReport


class PreparedStep(RecipeStep):
    context: dict[str, JsonValue] = Field(default_factory=dict)


class PreparedRun(FrozenModel):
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


class HumanInput(FrozenModel):
    step_id: str
    actor_id: str
    reason: str = Field(min_length=1)
    payload: dict[str, JsonValue]


class Checkpoint(FrozenModel):
    run_id: str
    input_sha256: str
    ordinal: int = Field(ge=0)
    step_id: str
    result: StepResult | None
    report: StageReport
    actor_id: str
    actor_mode: Literal["person", "software"]
    action: HumanInput | None = None
    created_at: str
    turns: tuple[GenerationTurn, ...] = ()
    transcript: tuple[Message, ...] = ()
    usage_by_call: tuple[Usage, ...] = ()
    calls_used: int = Field(ge=0)
    estimated_tokens_used: int = Field(ge=0)
    elapsed_seconds: float = Field(ge=0)


class RunResult(FrozenModel):
    run_id: str
    status: Literal["complete", "paused", "invalid"]
    checkpoints: tuple[Checkpoint, ...]
    pending_step_id: str | None = None
