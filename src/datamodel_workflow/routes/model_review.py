"""Read-only review of an exact model result, without legacy row selectors."""

from collections.abc import Awaitable, Callable
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, TypeAdapter

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import TextSha256
from datamodel_workflow.datamodel.design.proposals import ModelProposal, PlanProposal
from datamodel_workflow.datamodel.validation.check_outcome import CheckEvidence
from datamodel_workflow.datamodel.validation.models import CompetencyQuestion
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error
from datamodel_workflow.http_transport.request_payloads import OntologyMergeDecision
from datamodel_workflow.runtime.model_review import ModelReviews
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.steps.kinds.human import AcceptedRecord
from .ontology_responses import (
    MergeConflict,
    MergePatch,
    MergeReviewRow,
    MergeTargetDocument,
    OntologyViewerEntities,
)
from .thread_contracts import RequestModel


class ModelReviewRequest(RequestModel):
    reference: ArtifactRef
    comparison: ArtifactRef | None = None


class ModelReviewComparison(BaseModel):
    reference: ArtifactRef
    proposal: ModelProposal
    authority: Literal["accepted_result", "draft_comparison"]
    acceptance: AcceptedRecord | None


class ModelReviewPlan(BaseModel):
    reference: ArtifactRef
    proposal: PlanProposal


class ModelReviewFile(BaseModel):
    path: str
    kind: Literal["tbox", "shapes"]
    editable: bool
    before_sha256: TextSha256 | None
    after_sha256: TextSha256
    before_content: str | None
    after_content: str


class ModelReviewGraph(BaseModel):
    sha256: TextSha256
    content: str
    entities: OntologyViewerEntities
    warnings: tuple[str, ...]


class ModelReviewBase(BaseModel):
    reference: ArtifactRef
    proposal: ModelProposal
    report: StageReport
    check_evidence: CheckEvidence | None
    comparison: ModelReviewComparison | None


class ModelReviewUnavailable(ModelReviewBase):
    status: Literal["unavailable"]
    reason: Literal["private_context", "missing_context", "invalid_candidate"]


class ModelReviewReady(ModelReviewBase):
    status: Literal["ready"]
    snapshot: DatamodelSnapshotRef
    target_module_id: str
    target_module_path: str
    target_documents: tuple[MergeTargetDocument, ...]
    review_sha256: TextSha256
    owned_namespaces: tuple[str, ...]
    plan: ModelReviewPlan | None
    plan_availability: Literal["available", "unavailable"]
    base_cqs: tuple[CompetencyQuestion, ...]
    files: tuple[ModelReviewFile, ...]
    graph: ModelReviewGraph
    snippet: ModelReviewGraph
    rows: tuple[MergeReviewRow, ...]
    tbox_additions_nt: str
    tbox_removals_nt: str
    shape_additions_nt: str
    shape_removals_nt: str


type ModelReviewResponse = ModelReviewReady | ModelReviewUnavailable


class ModelMergePreviewRequest(RequestModel):
    reference: ArtifactRef
    expected_review_sha256: TextSha256
    decisions: tuple[OntologyMergeDecision, ...]


class ModelMergePreviewBase(BaseModel):
    reference: ArtifactRef
    review_sha256: TextSha256
    patch: MergePatch
    conflicts: tuple[MergeConflict, ...]


class ModelMergeConflicts(ModelMergePreviewBase):
    status: Literal["conflicts"]


class ModelMergeReady(ModelMergePreviewBase):
    """An authored proposal ready for the ordinary checked edit, without authority."""

    status: Literal["ready"]
    proposal: ModelProposal
    proposal_sha256: TextSha256
    abox_dropped_triples: int
    abox_dropped_subjects: tuple[str, ...]
    abox_transform_skipped: bool


type ModelMergePreviewResponse = ModelMergeReady | ModelMergeConflicts


def create_model_review_router(
    *,
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    scope: Callable[..., Awaitable[ThreadScope]],
) -> APIRouter:
    router = APIRouter(prefix="/api/results", tags=["result review"])

    @router.post("/model-review", response_model=ModelReviewResponse)
    async def review(
        body: ModelReviewRequest, owner: ThreadScope = Depends(scope)
    ) -> ModelReviewResponse:
        with domain_errors(map_pipeline_error):
            runtime = await service_factory()
            payload = await ModelReviews(runtime.results).read(
                body.reference, owner, body.comparison
            )
            return TypeAdapter(ModelReviewResponse).validate_python(payload)

    @router.post("/model-review/preview", response_model=ModelMergePreviewResponse)
    async def preview(
        body: ModelMergePreviewRequest, owner: ThreadScope = Depends(scope)
    ) -> ModelMergePreviewResponse:
        with domain_errors(map_pipeline_error):
            runtime = await service_factory()
            payload = await ModelReviews(runtime.results, runtime.authorize).preview(
                body.reference,
                owner,
                body.expected_review_sha256,
                tuple(
                    decision.model_dump(exclude_none=True)
                    for decision in body.decisions
                ),
            )
            return TypeAdapter(ModelMergePreviewResponse).validate_python(payload)

    return router
