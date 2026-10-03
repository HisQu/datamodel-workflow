"""Explicit public thread views; persisted worker state is never a response schema."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import ConfigDict, Field, field_serializer, field_validator

from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from datamodel_workflow.generation.saved_artifacts import (
    SavedArtifactSelector,
)
from .validation_responses import ValidationReportView
from ..threads.run_preview import WorkflowPreview
from datamodel_workflow.datamodel.validation.review import CQReviewQuestion
from datamodel_workflow.threads.models import (
    ModellingDraftRef,
    Status,
    declared_reference_fields,
)
from datamodel_workflow.core.scopes import ThreadScope
from .thread_item_responses import (
    ContinuationPreview as ContinuationPreview,
    PublicCarriedDraft as PublicCarriedDraft,
    PublicReference as PublicReference,
    PublicThreadItemView as PublicThreadItemView,
)


class CurrentDraftView(PublicReference):
    item_id: ReferenceId
    revision: int


class StageReviewGateView(PublicReference):
    attempt_id: ReferenceId
    stage_id: ReferenceId
    checkpoint_item_id: ReferenceId
    checkpoint_sha256: TextSha256


class ContinuationSourceView(PublicReference):
    thread_id: ReferenceId
    revision: int


class PublicThreadView(ThreadScope):
    model_config = ConfigDict(frozen=True, extra="ignore")

    thread_id: ReferenceId = Field(alias="_id")
    task: Literal["annotation", "datamodel", "extraction"]
    branch: str
    documents: list[DocumentRef]
    status: Status
    lane: Literal["interactive", "batch"]
    revision: int
    current_draft: CurrentDraftView | None
    current_attempt_id: str | None
    created_at: datetime
    updated_at: datetime
    intent_preview: str | None = None
    message_preview: str | None = None
    model_draft: ModellingDraftRef | None = None
    accepted_revision: int | None = None
    continuation_source: ContinuationSourceView | None = None
    pending_stage_review: StageReviewGateView | None = None
    continuation_incomplete: bool = False
    retry_at: datetime | None = None
    last_error: str | None = None
    recipe_id: str | None = None
    name: str | None = None
    result_types: tuple[str, ...] = ()
    read_revision: int | None = Field(default=None, ge=0)
    unread: bool | None = None

    @field_validator("documents", mode="before")
    @classmethod
    def public_documents(cls, value: Any) -> Any:
        if isinstance(value, (list, tuple)):
            return [declared_reference_fields(DocumentRef, item) for item in value]
        return value

    @field_validator("model_draft", mode="before")
    @classmethod
    def public_model_draft(cls, value: Any) -> Any:
        return declared_reference_fields(ModellingDraftRef, value)

    @field_serializer("created_at", "updated_at", when_used="json")
    def timestamp(self, value: datetime) -> str:
        # Match the established FastAPI datetime wire representation, including
        # naive UTC values returned by PyMongo.
        return value.isoformat()

    @field_serializer("retry_at", when_used="json")
    def optional_timestamp(self, value: datetime | None) -> str | None:
        return self.timestamp(value) if value is not None else None


class ThreadEventsView(PublicReference):
    thread: PublicThreadView
    items: list[PublicThreadItemView]
    next_sequence: int


class DraftExtractionThreadView(PublicReference):
    thread: PublicThreadView
    authority: Literal["draft", "released"]
    release_authorized: bool


class ProvenanceView(PublicReference):
    format: Literal["nt"]
    sha256: TextSha256
    content: str


class ShareExampleView(PublicReference):
    eligible: bool
    shared: bool
    accepted_revision: int


class CapabilityStages(PublicReference):
    intent: bool
    annotation: bool
    datamodel: bool = False
    extraction: bool = False


class CapabilityContextOptions(PublicReference):
    knowledge_modes: list[Literal["full", "ranked"]]
    max_example_count: int
    default_example_count: int | None
    interpretation_allowed: bool
    default_knowledge_mode: Literal["full", "ranked"]
    default_interpretation_allowed: bool
    schema_term_modes: list[Literal["extend_owned", "existing_only"]] = Field(
        default_factory=list
    )
    default_schema_term_mode: Literal["extend_owned", "existing_only"] | None = None


class ThreadCapabilities(PublicReference):
    can_save_intent: bool
    annotation_ready: bool
    reasons: list[str]
    datamodel_generation_ready: bool = False
    datamodel_reasons: list[str] = Field(default_factory=list)
    max_batch_documents: int = 0
    connection_routes: list[str] = Field(default_factory=list)
    extraction_ready: bool = False
    extraction_reasons: list[str] = Field(default_factory=list)
    saved_extraction_ready: bool = False
    saved_extraction_reasons: list[str] = Field(default_factory=list)
    publication_ready: bool = False
    publication_reason: str | None = None
    stages: CapabilityStages
    context_options: CapabilityContextOptions | None = None


class SavedArtifactCandidateView(PublicReference):
    selector: SavedArtifactSelector
    kind: str
    source_type: Literal["draft", "stage_checkpoint"]
    created_at: datetime | None = None
    draft_revision: int | None = None
    summary: str


class SavedArtifactsView(PublicReference):
    items: list[SavedArtifactCandidateView]
    next_after_sequence: int | None


class BatchMemberView(PublicReference):
    document_id: str
    thread_id: str
    status: Status
    draft_item_id: str | None
    last_error: str | None
    pending_stage_review: StageReviewGateView | None = None


class ThreadBatchView(PublicReference):
    batch_id: str
    branch: str
    task: Literal["annotation", "datamodel", "extraction"]
    created_at: datetime
    total: int
    finished: int
    items: list[BatchMemberView]
    authority: Literal["draft", "released"] | None = None
    release_authorized: bool | None = None
    model_draft: ModellingDraftRef | None = None
    candidate_sha256: str | None = None
    release_sha256: str | None = None


class BatchPreviewItem(PublicReference):
    document_id: str
    preview: WorkflowPreview


class DatamodelBatchPreview(PublicReference):
    task: Literal["annotation", "datamodel", "extraction"]
    prepared_input_sha256: str
    items: list[BatchPreviewItem]


class PublicationReadiness(PublicReference):
    expected_head_sha: str
    expected_revision: int
    draft_item_id: str | None
    draft_revision: int | None
    questions: list[CQReviewQuestion]
    existing_questions: list[CQReviewQuestion]
    accepted_fixture_ids: list[str]
    required_fixture_question_ids: list[str]
    shape_review_status: str
    blockers: list[str]


class PublicationPreparation(PublicReference):
    candidate_sha256: str
    acknowledgement_sha256: str
    expected_head_sha: str
    source_and_output_hashes: dict[str, str]
    owned_source_review: dict[str, str]
    report: ValidationReportView


class PublicationReceipt(PublicReference):
    commit_sha: str
    tag: str
    candidate_sha256: str
