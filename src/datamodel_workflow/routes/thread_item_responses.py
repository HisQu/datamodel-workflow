"""Explicit public item projections omit persisted worker and provider replay state."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self
import json

from fastapi.encoders import jsonable_encoder

from pydantic import BaseModel, ConfigDict, Field, RootModel, field_serializer

from datamodel_workflow.core.errors import stored_data_errors
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from datamodel_workflow.core.context import DatamodelSnapshotRef
from ..generation.context import SourceSection
from ..generation.stages.modelling import PlanProposal, ModelProposal, CQProposal
from ..generation.modelling_inputs import ArtifactProposal
from ..generation.modelling_output import CQChange
from ..threads.context_models import (
    CarriedMessage,
    CarriedQuestion,
    CarriedLineage,
    ExtractionExceptionContext,
)
from datamodel_workflow.core.scopes import AcceptedScope
from ..threads.run_preview import SelectedAnnotationPreview, SelectedArtifactPreview
from ..generation.context import PreparedRun
from ..generation.modelling_inputs import PreparedModellingRun, SelectedCQs
from ..extraction.prepared import PreparedExtractionRun
from ..threads.prepared import PreparedWork
from ..threads.repository import ThreadRepository
from ..threads.models import Status
from gta.completion import ToolCall, Usage
from datamodel_workflow.generation.context import AnnotationDraft
from datamodel_workflow.core.reports import StageReport as GenerationReport
from ..generation.modelling_output import (
    DurableCandidate,
    DurableRound,
    AssistantSummary,
)
from ..generation.stages.artifacts import ABoxProposal, SHACLProposal, TBoxProposal
from ..generation.stages.assessments import AssessedArtifact
from ..generation.verification import VerificationArtifact
from ..extraction.models import ExtractionProposal
from datamodel_workflow.validation.models import DatasetCheckReport as ContractReport
from ..threads.item_bodies import StageReviewRequest
from ..threads.context_models import (
    CQDecisionLink,
    CQQuestionCollection,
    CQResolvedSource,
)
from ..threads.cq.contracts import CQDecisionRequest
from ..threads.models import ArtifactRevision, HumanModelEdit, HumanAnnotationEdit
from ..validation.review import ReviewedCQ
from ..threads.records import ThreadItemRecord, ThreadRecord


class PublicReference(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="ignore", from_attributes=True, populate_by_name=True
    )

    @classmethod
    def from_wire(cls, value: object) -> Self:
        """Validate service wire values using the nested domain JSON contracts."""
        with stored_data_errors():
            return cls.model_validate_json(json.dumps(jsonable_encoder(value)))


class UserMessageView(PublicReference):
    text: str


class DocumentsView(PublicReference):
    documents: tuple[DocumentRef, ...]


class AttemptView(PublicReference):
    prepared: PreparationDisplay | None = None
    attempt_id: ReferenceId
    intent_item_ids: tuple[ReferenceId, ...]
    documents: tuple[DocumentRef, ...]
    snapshot: DatamodelSnapshotRef
    prompt: ArtifactRevision | None = None
    mapping_recipe: ArtifactRevision | None = None
    cqs: tuple[ArtifactRevision, ...] = ()
    shapes: tuple[ArtifactRevision, ...] = ()
    connection_id: ReferenceId | None = None
    model_id: ReferenceId | None = None
    context_identity_sha256: TextSha256 | None = None
    example_documents: tuple[DocumentRef, ...] = ()
    example_selection_reason: str | None = None
    kind: Literal["annotation", "datamodel", "extraction"]
    input_sha256: TextSha256 | None = None
    prompt_sha256: TextSha256 | None = None
    candidate_sha256: TextSha256 | None = None
    source_document: DocumentRef | None = None


class TranscriptMessageView(PublicReference):
    role: Literal["system", "developer", "user", "assistant", "tool"]
    content: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None


class GenerationTurnView(PublicReference):
    messages: tuple[TranscriptMessageView, ...]
    raw_response: str
    assistant_message: TranscriptMessageView | None = None
    usage: Usage
    report: GenerationReport


class StageView(PublicReference):
    stage_id: str
    source_id: str | None
    proposal_kind: (
        Literal[
            "annotation",
            "cq",
            "plan",
            "model",
            "tbox",
            "abox",
            "shacl",
            "verification",
            "assessment",
        ]
        | None
    )
    proposal: (
        AnnotationDraft
        | CQProposal
        | PlanProposal
        | ModelProposal
        | TBoxProposal
        | ABoxProposal
        | SHACLProposal
        | VerificationArtifact
        | AssessedArtifact
        | None
    )
    report: GenerationReport
    transcript: tuple[TranscriptMessageView, ...]
    usage_by_call: tuple[Usage, ...]
    rounds: tuple[DurableRound, ...]
    candidate: DurableCandidate | None


class AnnotationOutputView(PublicReference):
    draft: AnnotationDraft | None
    report: GenerationReport
    section_spans: tuple[tuple[int, int], ...]
    status: Literal["valid", "needs_review"] | None = None
    turns: tuple[GenerationTurnView, ...] = ()
    copied_from: str | None = None


class ModellingOutputView(PublicReference):
    kind: Literal[
        "datamodel",
        "cqs",
        "plan",
        "tbox",
        "abox",
        "shacl",
        "verification",
        "assessment",
    ]
    schema_version: Literal[1]
    status: Literal["proposed", "needs_review"]
    input_sha256: str
    prompt_sha256: str
    selected_cq_stage_id: str | None = None
    selected_plan_stage_id: str | None = None
    selected_model_stage_id: str | None = None
    selected_artifact_stage_id: str | None = None
    report: GenerationReport
    stages: tuple[StageView, ...]
    assistant_messages: tuple[AssistantSummary, ...]
    cq_changes: tuple[CQChange, ...] = ()


class ExtractionOutputView(PublicReference):
    kind: Literal["extraction"]
    schema_version: Literal[1]
    status: Literal["proposed", "needs_review"]
    candidate_sha256: TextSha256
    run_input_sha256: TextSha256
    proposal: ExtractionProposal | None
    report: GenerationReport
    checker_report: ContractReport | None
    unassessed_cqs: tuple[str, ...]
    interpretation_present: bool
    turns: tuple[GenerationTurnView, ...]


class CheckpointView(PublicReference):
    schema_version: Literal[1]
    run_id: ReferenceId
    input_sha256: TextSha256
    prompt_sha256: TextSha256
    prompt_source_sha256: TextSha256
    resolved_workflow_sha256: TextSha256 | None = None
    ordinal: int
    previous_checkpoint_sha256: TextSha256 | None = None
    stage: StageView
    bound_inputs_sha256: TextSha256
    rendered_messages_sha256: TextSha256
    calls_used: int
    estimated_tokens_used: int
    checkpoint_sha256: TextSha256


PublicDraftContent = AnnotationOutputView | ModellingOutputView | ExtractionOutputView


class DraftView(PublicReference):
    attempt_id: ReferenceId
    revision: int
    annotation_links: tuple[ReferenceId, ...] = ()
    ontology_links: tuple[ReferenceId, ...] = ()
    human_model_edit: HumanModelEdit | None = None
    human_annotation_edit: HumanAnnotationEdit | None = None
    content: PublicDraftContent


class StatusView(PublicReference):
    from_status: Status = Field(alias="from")
    to: Status
    reason: str | None = None


class AcceptedView(PublicReference):
    operation_id: ReferenceId
    scope: AcceptedScope
    accepted_revision: int
    draft_item_id: ReferenceId


class ModelReviewView(PublicReference):
    draft_item_id: ReferenceId
    draft_revision: int
    decision: Literal["reviewed", "changes_requested"]
    input_sha256: TextSha256
    prompt_sha256: TextSha256
    reviewer_id: ReferenceId
    output_sha256: TextSha256


class CQReviewView(ModelReviewView):
    cq_stage_id: ReferenceId | None = None
    cq_sha256: TextSha256 | None = None


class ArtifactReviewView(ModelReviewView):
    artifact_kind: Literal[
        "plan", "tbox", "abox", "shacl", "verification", "assessment"
    ]
    artifact_stage_id: ReferenceId | None = None
    proposal_sha256: TextSha256 | None = None


class ExtractionReviewView(PublicReference):
    draft_item_id: ReferenceId
    draft_revision: int
    decision: Literal["reviewed", "changes_requested"]
    candidate_sha256: TextSha256
    run_input_sha256: TextSha256
    reviewer_id: ReferenceId
    authority: Literal["draft"]
    release_authorized: Literal[False]
    current_sample_cqs: tuple[ReviewedCQ, ...] | None = None
    assessment_sha256: TextSha256 | None = None


class StageReviewView(PublicReference):
    request: StageReviewRequest
    reviewer_id: ReferenceId


class CQDecisionView(PublicReference):
    request: CQDecisionRequest
    sources: tuple[CQResolvedSource, ...]
    result: CQQuestionCollection
    result_sha256: TextSha256
    links: tuple[CQDecisionLink, ...]
    actor_id: ReferenceId


class PublicItemEnvelope(PublicReference):
    model_config = ConfigDict(
        frozen=True, extra="ignore", from_attributes=True, populate_by_name=True
    )
    storage_id: str = Field(alias="_id")
    item_id: ReferenceId
    thread_id: ReferenceId
    sequence: int
    created_at: datetime | None = None

    @field_serializer("created_at", when_used="json")
    def timestamp(self, value: datetime | None) -> str | None:
        return value.isoformat() if value is not None else None


class CarryForwardView(PublicReference):
    source_thread_id: ReferenceId
    source_revision: int
    context: ContinuationPreview


class CompactionView(PublicReference):
    context: ContinuationPreview


class PublicUserMessageItem(PublicItemEnvelope):
    type: Literal["user_message"]
    body: UserMessageView


class PublicDocumentsItem(PublicItemEnvelope):
    type: Literal["documents"]
    body: DocumentsView


class PublicAttemptItem(PublicItemEnvelope):
    type: Literal["attempt"]
    body: AttemptView


class PublicDraftItem(PublicItemEnvelope):
    type: Literal["draft"]
    body: DraftView


class PublicStatusItem(PublicItemEnvelope):
    type: Literal["status"]
    body: StatusView


class PublicAcceptedItem(PublicItemEnvelope):
    type: Literal["accepted"]
    body: AcceptedView


class PublicModelReviewItem(PublicItemEnvelope):
    type: Literal["model_review"]
    body: ModelReviewView


class PublicCQReviewItem(PublicItemEnvelope):
    type: Literal["cq_review"]
    body: CQReviewView


class PublicArtifactReviewItem(PublicItemEnvelope):
    type: Literal["artifact_review"]
    body: ArtifactReviewView


class PublicExtractionReviewItem(PublicItemEnvelope):
    type: Literal["extraction_review"]
    body: ExtractionReviewView


class PublicStageCheckpointItem(PublicItemEnvelope):
    type: Literal["stage_checkpoint"]
    body: CheckpointView


class PublicStageReviewItem(PublicItemEnvelope):
    type: Literal["stage_review"]
    body: StageReviewView


class PublicCQDecisionItem(PublicItemEnvelope):
    type: Literal["cq_decision"]
    body: CQDecisionView


class PublicCarryForwardItem(PublicItemEnvelope):
    type: Literal["carry_forward"]
    body: CarryForwardView


class PublicCompactionItem(PublicItemEnvelope):
    type: Literal["compaction"]
    body: CompactionView


PublicItem = Annotated[
    PublicUserMessageItem
    | PublicDocumentsItem
    | PublicAttemptItem
    | PublicDraftItem
    | PublicStatusItem
    | PublicAcceptedItem
    | PublicModelReviewItem
    | PublicCQReviewItem
    | PublicArtifactReviewItem
    | PublicExtractionReviewItem
    | PublicStageCheckpointItem
    | PublicStageReviewItem
    | PublicCQDecisionItem
    | PublicCarryForwardItem
    | PublicCompactionItem,
    Field(discriminator="type"),
]


class PublicThreadItemView(RootModel[PublicItem]):
    """Discriminated public item; storage additions are omitted by each projection."""


def public_item(
    item: ThreadItemRecord, prepared: PreparedWork | None = None
) -> PublicThreadItemView:
    """Project the known envelope and the declared body for its audit kind."""
    with stored_data_errors():
        view = PublicThreadItemView.model_validate(item)
        if isinstance(view.root, PublicAttemptItem):
            body = view.root.body.model_copy(
                update={
                    "prepared": preparation_display(prepared)
                    if prepared is not None
                    else None
                }
            )
            return PublicThreadItemView(view.root.model_copy(update={"body": body}))
        return view


class PublicCarriedDraft(PublicReference):
    thread_id: str
    item_id: str
    revision: int
    plan: PlanProposal | None = None
    model: ModelProposal | None = None
    cqs: CQProposal | None = None
    artifact_kind: (
        Literal["plan", "tbox", "abox", "shacl", "verification", "assessment"] | None
    ) = None
    artifact: ArtifactProposal | None = None
    review: Literal["reviewed", "changes_requested"] | None = None


class ContinuationPreview(PublicReference):
    schema_version: Literal[1]
    original_intent: CarriedMessage
    active_corrections: tuple[CarriedMessage, ...]
    pending_notes: tuple[CarriedMessage, ...]
    current_draft: PublicCarriedDraft | None
    prior_draft: PublicCarriedDraft | None = None
    questions: tuple[CarriedQuestion, ...]
    unresolved: tuple[str, ...]
    cq_changes: tuple[CQChange, ...] = ()
    source_refs: tuple[DocumentRef, ...]
    lineage: tuple[CarriedLineage, ...] = ()
    extraction_exception: ExtractionExceptionContext | None = None


class PreparationSource(PublicReference):
    source_id: str
    document: DocumentRef


class ModellingInputsDisplay(PublicReference):
    intent: str
    sources: tuple[PreparationSource, ...]
    selected_cqs: SelectedCQs | None = None
    selected_annotations: tuple[SelectedAnnotationPreview, ...] = ()
    selected_artifacts: tuple[SelectedArtifactPreview, ...] = ()


class PreparationDisplay(PublicReference):
    document: DocumentRef | None = None
    inputs: ModellingInputsDisplay | None = None
    source: PreparationSource | None = None
    header: SourceSection | None = None
    subentries: tuple[SourceSection, ...] = ()
    snapshot: DatamodelSnapshotRef | None = None
    allowed_labels: tuple[str, ...] = ()


def preparation_display(prepared: PreparedWork) -> PreparationDisplay:
    """Select only review display inputs from the verified frozen preparation."""
    if isinstance(prepared, PreparedRun):
        return PreparationDisplay(
            document=prepared.document,
            header=prepared.header,
            subentries=prepared.subentries,
            snapshot=prepared.snapshot,
            allowed_labels=prepared.allowed_labels,
        )
    if isinstance(prepared, PreparedModellingRun):
        inputs = prepared.inputs
        return PreparationDisplay(
            snapshot=inputs.scope.snapshot,
            inputs=ModellingInputsDisplay(
                intent=inputs.instruction.intent,
                sources=tuple(
                    PreparationSource.model_validate(source)
                    for source in inputs.evidence.sources
                ),
                selected_cqs=inputs.reuse.selected_cqs,
                selected_annotations=tuple(
                    SelectedAnnotationPreview.model_validate(row)
                    for row in inputs.reuse.selected_annotations
                ),
                selected_artifacts=tuple(
                    SelectedArtifactPreview.model_validate(row)
                    for row in inputs.reuse.selected_artifacts
                ),
            ),
        )
    if isinstance(prepared, PreparedExtractionRun):
        return PreparationDisplay(
            source=PreparationSource.model_validate(prepared.source)
        )
    raise AssertionError("unhandled frozen preparation")


async def public_items(
    repository: ThreadRepository, thread: ThreadRecord, items: list[ThreadItemRecord]
) -> list[PublicThreadItemView]:
    """Hydrate each displayed attempt once through the authorized repository loader."""
    preparations: dict[str, PreparedWork] = {}
    result: list[PublicThreadItemView] = []
    for item in items:
        prepared = None
        if item.type == "attempt" and item.body.prepared is not None:
            attempt_id = item.body.attempt_id
            if attempt_id not in preparations:
                preparations[attempt_id] = await repository.prepared_for(
                    thread, attempt_id
                )
            prepared = preparations[attempt_id]
        result.append(public_item(item, prepared))
    return result


for _projection in (
    AttemptView,
    CarryForwardView,
    CompactionView,
    PublicAttemptItem,
    PublicCarryForwardItem,
    PublicCompactionItem,
    PublicThreadItemView,
):
    _projection.model_rebuild()
