"""Read-only projection of exact prepared thread inputs before provider execution."""

from __future__ import annotations


from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


from ..generation.context import (
    CompletionSelection,
    PreparedExampleSource,
)
from ..generation.applicability import RecipeApplicability
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.core.result_kinds import SavedArtifactKind
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from ..generation.stages.modelling import ProposedQuestion
from datamodel_workflow.core.text_references import DocumentRef
from ..corpus.config import CorpusSearchPolicy


class PreviewModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", from_attributes=True)


class PreviewMessage(PreviewModel):
    role: str
    content: str


class PreviewCall(PreviewModel):
    source_id: str | None = None
    messages: list[PreviewMessage]
    estimated_prompt_tokens: int
    estimated_request_tokens: int


class PreviewStage(PreviewModel):
    stage_id: str
    parser: str
    depends_on: list[str]
    inputs: dict[str, str] = Field(default_factory=dict)
    status: Literal["ready", "awaiting_output"]
    messages: list[PreviewMessage] | None = None
    estimated_prompt_tokens: int | None = None
    estimated_request_tokens: int | None = None
    source_id: str | None = None
    sources: list[PreviewCall] | None = None
    tools: list[str] | None = None


class PreviewPrompt(PreviewModel):
    source: PromptSource
    sha256: str
    set_id: str


class PreviewContext(PreviewModel):
    identity_sha256: str | None
    knowledge_mode: Literal["full", "ranked"]
    interpretation_allowed: bool | None


class PreviewMaterial(PreviewModel):
    alias: str
    document: DocumentRef
    source_id: str
    role: Literal["primary", "reference"]


class PreviewExampleGroup(PreviewModel):
    task: Literal["annotation", "datamodel"]
    examples: list[DocumentRef]
    example_sources: list[PreparedExampleSource]
    requested_count: int | None
    actual_count: int
    selection_reason: str
    selection_warnings: list[str]


class SelectedCQPreview(PreviewModel):
    thread_id: str
    decision_item_id: str
    result_sha256: str
    questions: list[ProposedQuestion]
    unresolved: list[str]


class SelectedArtifactPreview(PreviewModel):
    alias: str
    kind: SavedArtifactKind
    origin: SavedArtifactOrigin


class SelectedAnnotationPreview(PreviewModel):
    source_id: str
    document: DocumentRef
    snapshot_sha256: str
    accepted_revision: int
    content_sha256: str


class PreviewSearchPolicy(PreviewModel):
    query_mode: Literal["terms_any"]
    ranking: Literal["text_score_desc"]
    policy: CorpusSearchPolicy


class WorkflowPreview(PreviewModel):
    task: Literal["annotation", "datamodel"]
    prepared_input_sha256: str
    applicability: RecipeApplicability | None = None
    prompt: PreviewPrompt
    selection: CompletionSelection
    sources: list[DocumentRef]
    reference_materials: list[DocumentRef] = Field(default_factory=list)
    materials: list[PreviewMaterial] = Field(default_factory=list)
    examples: list[DocumentRef]
    example_groups: list[PreviewExampleGroup] = Field(default_factory=list)
    example_requested_count: int | None = None
    example_actual_count: int
    example_sources: list[PreparedExampleSource]
    example_selection_reason: str | None
    example_selection_warnings: list[str]
    context: PreviewContext
    stages: list[PreviewStage]
    selected_cqs: SelectedCQPreview | None = None
    selected_annotations: list[SelectedAnnotationPreview] = Field(default_factory=list)
    selected_artifacts: list[SelectedArtifactPreview] = Field(default_factory=list)
    corpus_search: PreviewSearchPolicy | None = None
