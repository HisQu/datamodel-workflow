"""Explicit public thread views; persisted worker state is never a response schema."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, overload

from pydantic import ConfigDict, Field, field_serializer, field_validator

from datamodel_workflow.core.errors import stored_data_errors
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from datamodel_workflow.core.context import DatamodelSnapshotRef
from ..datamodel_snapshots.models import ManifestSource
from ..generation.context import CompletionSelection, SourceSection
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.core.result_kinds import SavedArtifactKind
from datamodel_workflow.generation.saved_artifacts import (
    SavedArtifactSelector,
    SavedProposal,
)
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from ..generation.stages.modelling import ProposedQuestion
from ..generation.modelling_inputs import AnnotationSourceInput
from datamodel_workflow.core.scopes import AcceptedScope
from ..threads.cq.contracts import CatalogueCQSource
from .validation_responses import ValidationReportView
from ..threads.run_preview import PreviewMessage, WorkflowPreview
from ..validation.models import CompetencyQuestion
from ..validation.review import CQReviewQuestion
from datamodel_workflow.threads.models import (
    ModellingDraftRef,
    Status,
    declared_reference_fields,
)
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.records import ThreadRecord
from .thread_item_responses import (
    CheckpointView,
    ContinuationPreview as ContinuationPreview,
    PublicCarriedDraft as PublicCarriedDraft,
    PublicReference as PublicReference,
    PublicThreadItemView as PublicThreadItemView,
    public_item as public_item,
    public_items as public_items,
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


@overload
def public_thread(thread: ThreadRecord) -> PublicThreadView: ...


@overload
def public_thread(thread: None) -> None: ...


def public_thread(thread: ThreadRecord | None) -> PublicThreadView | None:
    """Project known public fields, preserving omission and derived display state."""
    if thread is None:
        return None
    with stored_data_errors():
        selected = {
            field.alias or name: getattr(thread, name)
            for name, field in PublicThreadView.model_fields.items()
            if name in thread.model_fields_set
        }
        work = thread.work
        selected.update(
            {
                "pending_stage_review": thread.pending_stage_review,
                "continuation_incomplete": thread.continuation_pending is not None,
                "retry_at": work.not_before
                if work is not None and thread.status == "queued"
                else None,
                "last_error": work.last_error if work is not None else None,
            }
        )
        return PublicThreadView.model_validate(selected)


class AnnotationPreparationView(PublicReference):
    document: DocumentRef
    intent: str
    header: SourceSection
    subentries: tuple[SourceSection, ...]
    snapshot: DatamodelSnapshotRef
    selection: CompletionSelection
    prompt_source: PromptSource
    prompt_set_id: str
    prompt_id: str
    prompt_sha256: str
    messages: list[PreviewMessage]
    allowed_labels: tuple[str, ...]
    example_documents: tuple[DocumentRef, ...]
    example_selection_reason: str | None
    estimated_prompt_tokens: int
    max_output_tokens: int | None
    estimated_output_tokens: int | None = None
    request_token_budget: int | None
    temperature: float | None


class AcceptanceReceipt(PublicReference):
    operation_id: str
    accepted_revision: int
    scope: AcceptedScope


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
    kind: SavedArtifactKind
    source_type: Literal["draft", "stage_checkpoint"]
    created_at: datetime | None = None
    draft_revision: int | None = None
    summary: str


class SavedArtifactsView(PublicReference):
    items: list[SavedArtifactCandidateView]
    next_after_sequence: int | None


class CatalogueQuestionView(PublicReference):
    source: CatalogueCQSource
    proposal: ProposedQuestion
    catalogue_question: CompetencyQuestion


class CatalogueModuleView(PublicReference):
    module_id: str
    source: ManifestSource
    questions: list[CatalogueQuestionView]


class CQCatalogueView(PublicReference):
    closure_sha256: str
    modules: list[CatalogueModuleView]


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


class ThreadBatchSummary(PublicReference):
    batch_id: str
    branch: str
    task: Literal["annotation", "datamodel", "extraction"]
    created_at: datetime
    total: int
    document_ids: list[str] = Field(default_factory=list)
    authority: Literal["draft", "released"] | None = None
    release_authorized: bool | None = None
    candidate_sha256: str | None = None
    model_draft: ModellingDraftRef | None = None
    release_sha256: str | None = None


class BatchPreviewItem(PublicReference):
    document_id: str
    preview: WorkflowPreview


class DatamodelBatchPreview(PublicReference):
    task: Literal["datamodel"]
    prepared_input_sha256: str
    items: list[BatchPreviewItem]


class ExtractionPilotSummary(PublicReference):
    @field_serializer("created_at", when_used="json")
    def timestamp(self, value: datetime) -> str:
        return value.isoformat()

    pilot_id: str
    thread_id: str
    candidate_sha256: str
    created_at: datetime
    model_draft: ModellingDraftRef | None = None


class ExtractionPilotMember(PublicReference):
    source: DocumentRef
    status: str
    thread_id: str | None = None
    attempt_id: str | None = None
    draft_item_id: str | None = None
    draft_revision: int | None = None
    review_item_id: str | None = None
    technical_valid: bool | None = None
    unassessed_cqs: list[str] = Field(default_factory=list)


class ExtractionPilotView(ExtractionPilotSummary):
    authority: Literal["draft"]
    release_authorized: Literal[False]
    total: int
    counts: dict[str, int]
    unassessed_cq_count: int
    members: list[ExtractionPilotMember]


class ExtractionPilotPage(PublicReference):
    items: list[ExtractionPilotSummary]
    next_after: str | None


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


class StageBoundInput(PublicReference):
    port: str
    producer_id: str | None = None
    binding_id: str | None = None
    kind: SavedArtifactKind | Literal["annotation", "cq"] | None
    sha256: TextSha256
    proposal: SavedProposal
    origin: SavedArtifactOrigin | None = None


class StageSourceRef(PublicReference):
    source_id: str
    document: DocumentRef


class StageReviewDetail(PublicReference):
    gate: StageReviewGateView
    bound_inputs: list[StageBoundInput]
    source_refs: list[StageSourceRef]
    annotation_sources: list[AnnotationSourceInput]
    stage_leaves: list[CheckpointView]
