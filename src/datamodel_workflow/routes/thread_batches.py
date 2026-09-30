"""Scoped HTTP contract for durable batches of ordinary thread jobs."""


from ..connections.usage import ConnectionUsageService
from ..connections.usage_models import ResourceUsagePolicy, UsageContext, UsageSummary
from ..errors import InvalidRequest
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Annotated, Any, Self

from fastapi import APIRouter, Depends, Query
from pydantic import Field, field_validator, model_validator

from ..corpus.config import CorpusPolicy
from ..extraction.candidate import ExtractionCandidate
from ..extraction.prepared import PreparedExtractionRun
from ..generation.context import CompletionSelection, PreparedRun, WorkflowContextChoice
from ..generation.limits import OutputChoice
from ..generation.modelling import PreparedModellingRun
from ..generation.prompts import PersonalPromptChoice
from ..text_references import ReferenceId, TextSha256
from ..threads.batch_inputs import BatchMemberInputs
from ..threads.cq.decisions import load_cq_decision_item
from ..threads.cq.catalogue import CatalogueReader, PinnedCQCatalogue
from ..threads.batches import BatchService, BatchTask, PrepareBatch
from ..threads.models import ModellingDraftRef, Status, ThreadScope
from ..threads.discovery import HISTORY_PAGE_SIZE, HISTORY_PAGE_LIMIT, HISTORY_SEARCH_LENGTH
from ..threads.prepared import CheckFrozenSources
from ..threads.service import ThreadService
from .thread_contracts import (
    RequestModel,
    StartAnnotation,
    thread_errors,
    thread_scope_dependency,
)
from .thread_extraction import PrepareExtraction, ReleasedPrepare, SavedCandidateFactory
from .thread_modelling import PrepareModel, read_pinned_catalogue
from .thread_reprocessing import create_reprocessing_router
from .thread_responses import DatamodelBatchPreview, ThreadBatchView


class BatchRequest(RequestModel):
    branch: str = Field(default="main", min_length=1, max_length=120)
    task: BatchTask = "annotation"
    document_ids: list[str] = Field(min_length=1)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection | None = None
    output_choice: OutputChoice | None = None
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    model_draft: ModellingDraftRef | None = None
    candidate_sha256: TextSha256 | None = None
    release_sha256: TextSha256 | None = None
    member_inputs: dict[ReferenceId, BatchMemberInputs] = Field(default_factory=dict)

    @model_validator(mode="after")
    def task_inputs(self) -> Self:
        if self.task == "extraction":
            if self.candidate_sha256 is None or (self.model_draft is None) == (self.release_sha256 is None):
                raise ValueError("extraction batch requires a candidate hash and either a saved draft or released contract")
            if self.personal_prompt is not None:
                raise ValueError("extraction batch uses its pinned candidate prompt")
        elif self.model_draft is not None or self.candidate_sha256 is not None or self.release_sha256 is not None:
            raise ValueError("non-extraction batch cannot bind an extraction candidate")
        if self.task != "datamodel" and self.context_choice is not None:
            raise ValueError("context choice is only supported by a datamodel batch")
        if self.member_inputs and self.task != "datamodel":
            raise ValueError("saved member inputs are only supported by a datamodel batch")
        if not set(self.member_inputs) <= set(self.document_ids):
            raise ValueError("saved member inputs must belong to selected documents")
        if self.selection is None and self.release_sha256 is None:
            raise ValueError("provider selection is required unless a released contract supplies deterministic mapping")
        return self

    @field_validator("document_ids")
    @classmethod
    def unique_documents(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate document ID")
        if any(not item or len(item) > 120 for item in value):
            raise ValueError("invalid document ID")
        return value


class StartBatch(BatchRequest):
    batch_id: str = Field(min_length=1, max_length=105, pattern=r"^[a-zA-Z0-9_-]+$")
    expected_prepared_sha256: TextSha256 | None = None

    @model_validator(mode="after")
    def model_preview_required(self) -> Self:
        if self.task == "datamodel" and self.expected_prepared_sha256 is None:
            raise ValueError("datamodel batch requires a prepared cohort preview hash")
        if self.task != "datamodel" and self.expected_prepared_sha256 is not None:
            raise ValueError("prepared cohort hash is only supported by datamodel batches")
        return self


def create_batch_router(
    *, project_id: str, service_factory: Callable[[], Awaitable[ThreadService]],
    prepare: Callable[[StartAnnotation, ThreadScope], Awaitable[PreparedRun]],
    check_branch: Callable[[str], Awaitable[None]],
    corpus_policy: CorpusPolicy | Callable[[str], bool] | None = None,
    saved_candidate: SavedCandidateFactory | None = None,
    prepare_extraction: PrepareExtraction | None = None,
    prepare_model: PrepareModel | None = None,
    prepare_released_run: ReleasedPrepare | None = None,
    catalogue_reader: CatalogueReader | None = None,
    max_batch_documents: int,
    check_frozen_sources: CheckFrozenSources,
    usage_policy: ResourceUsagePolicy | None = None,
    check_reprocessing_sources: CheckFrozenSources | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/thread-batches", tags=["thread batches"])
    scope = thread_scope_dependency(project_id=project_id, corpus_policy=corpus_policy)

    async def batch_service() -> BatchService:
        return BatchService(await service_factory(), max_batch_documents=max_batch_documents)

    Owner = Annotated[ThreadScope, Depends(scope)]

    if check_reprocessing_sources is not None:
        router.include_router(create_reprocessing_router(scope=scope, batch_service=batch_service,
            check_branch=check_branch, check_sources=check_reprocessing_sources))

    async def read_catalogue(closure_sha256: str | None,
                             module_ids: tuple[str, ...] | None) -> PinnedCQCatalogue:
        return await read_pinned_catalogue(catalogue_reader, closure_sha256, module_ids)

    def modelling_items(body: BatchRequest) -> PrepareBatch:
        if prepare_model is None:
            raise InvalidRequest("datamodel batch is not configured", code="thread.batch.datamodel_not_configured")

        async def prepare_item(document_id: str, branch: str, intent: str,
                               selection: CompletionSelection | None,
                               personal_prompt: PersonalPromptChoice | None,
                                item_scope: ThreadScope) -> PreparedModellingRun:
            assert selection is not None
            inputs = body.member_inputs.get(document_id)
            options: dict[str, Any] = {}
            if body.output_choice is not None:
                options["output_choice"] = body.output_choice
            if inputs is not None and inputs.artifact_inputs:
                options["artifact_inputs"] = inputs.artifact_inputs
            if inputs is not None and inputs.cq_decision is not None:
                decision = await load_cq_decision_item(
                    await service_factory(), inputs.cq_decision.thread_id, item_scope,
                    inputs.cq_decision.item_id, branch=branch,
                    check_frozen_sources=check_frozen_sources,
                    catalogue_reader=read_catalogue if catalogue_reader is not None else None,
                )
                options["selected_cqs"] = decision.selected_cqs
            return await prepare_model(
                document_ids=(document_id,), intent=intent, branch=branch,
                selection=selection, scope=item_scope, personal_prompt=personal_prompt,
                context_choice=body.context_choice, **options,
            )

        return prepare_item

    @router.post("/preview", response_model=DatamodelBatchPreview, response_model_exclude_unset=True)
    async def preview(body: BatchRequest, owner: Owner) -> DatamodelBatchPreview:
        with thread_errors():
            if body.task != "datamodel":
                raise InvalidRequest("cohort preview requires a datamodel task", code="thread.batch.datamodel_required")
            await check_branch(body.branch)
            return DatamodelBatchPreview.from_wire(await (await batch_service()).preview(
                scope=owner, branch=body.branch, intent=body.intent,
                document_ids=body.document_ids, selection=body.selection,
                personal_prompt=body.personal_prompt,
                prepare=modelling_items(body),
            ))

    @router.post("", status_code=202, response_model=ThreadBatchView, response_model_exclude_unset=True)
    async def start(body: StartBatch, owner: Owner) -> ThreadBatchView:
        with thread_errors():
            await check_branch(body.branch)
            service = await batch_service()

            if body.task == "annotation":
                async def prepare_annotation_item(document_id: str, branch: str, intent: str,
                                       selection: CompletionSelection | None,
                                       personal_prompt: PersonalPromptChoice | None,
                                       item_scope: ThreadScope) -> PreparedRun:
                    assert selection is not None
                    return await prepare(StartAnnotation(
                        thread_id="batch_preview", document_id=document_id,
                        branch=branch, intent=intent, selection=selection,
                        output_choice=body.output_choice,
                        personal_prompt=personal_prompt, lane="batch",
                    ), item_scope)
                item_preparer: PrepareBatch = prepare_annotation_item
            elif body.task == "datamodel":
                item_preparer = modelling_items(body)
            elif body.release_sha256 is not None:
                if prepare_released_run is None:
                    raise InvalidRequest("released extraction batch is not configured", code="extraction.batch.release_not_configured")
                release_preparer = prepare_released_run
                selected_release = body.release_sha256

                async def prepare_released_item(document_id: str, branch: str, intent: str,
                                                selection: CompletionSelection | None,
                                                personal_prompt: PersonalPromptChoice | None,
                                                item_scope: ThreadScope) -> PreparedExtractionRun:
                    prepared = await release_preparer(item_scope, selected_release, document_id,
                                                       intent, selection, branch=branch,
                                                       output_choice=body.output_choice)
                    if prepared.candidate.candidate_sha256 != body.candidate_sha256:
                        raise InvalidRequest("released candidate differs from the selected expected identity", code="extraction.batch.candidate_mismatch")
                    return prepared
                item_preparer = prepare_released_item
            else:
                if saved_candidate is None or prepare_extraction is None:
                    raise InvalidRequest("draft extraction batch is not configured", code="extraction.batch.draft_not_configured")
                assert body.model_draft is not None and body.candidate_sha256 is not None
                draft = body.model_draft
                expected_candidate = body.candidate_sha256
                candidate_factory = saved_candidate
                extraction_factory = prepare_extraction
                candidate: ExtractionCandidate | None = None

                async def prepare_extraction_item(document_id: str, branch: str, intent: str,
                                       selection: CompletionSelection | None,
                                       personal_prompt: PersonalPromptChoice | None,
                                       item_scope: ThreadScope) -> PreparedExtractionRun:
                    assert selection is not None
                    nonlocal candidate
                    if candidate is None:
                        candidate = await candidate_factory(
                            service.service, item_scope, draft, branch,
                        )
                        if candidate.candidate_sha256 != expected_candidate:
                            raise InvalidRequest("saved modelling candidate changed; refresh its hash", code="extraction.batch.candidate_mismatch")
                    return await extraction_factory(
                        item_scope, candidate, document_id, intent, selection,
                        output_choice=body.output_choice,
                    )
                item_preparer = prepare_extraction_item

            return ThreadBatchView.from_wire(await service.start(
                batch_id=body.batch_id, scope=owner, branch=body.branch,
                intent=body.intent, document_ids=body.document_ids,
                selection=body.selection, personal_prompt=body.personal_prompt,
                prepare=item_preparer, task=body.task,
                model_draft=body.model_draft, candidate_sha256=body.candidate_sha256,
                release_sha256=body.release_sha256,
                context_choice=body.context_choice,
                expected_prepared_sha256=body.expected_prepared_sha256,
                member_inputs=body.member_inputs,
                output_choice=body.output_choice,
                check_frozen_sources=check_frozen_sources,
            ))

    @router.get("", response_model=list[ThreadBatchView], response_model_exclude_unset=True)
    async def listing(owner: Owner, branch: str, after: str = "",
                      limit: int = Query(default=HISTORY_PAGE_SIZE, ge=1, le=HISTORY_PAGE_LIMIT),
                      task: BatchTask | None = None, document_id: str | None = None,
                      status: Status | None = None,
                      q: str | None = Query(default=None, max_length=HISTORY_SEARCH_LENGTH),
                      corpus_id: str | None = Query(default=None, min_length=1, max_length=120),
                      created_after: datetime | None = None,
                      created_before: datetime | None = None) -> list[ThreadBatchView]:
        with thread_errors():
            await check_branch(branch)
            return [ThreadBatchView.from_wire(row) for row in await (await batch_service()).list_for(
                owner, branch, after=after, limit=limit, task=task, document_id=document_id,
                status=status, q=q, corpus_id=corpus_id,
                created_after=created_after, created_before=created_before,
            )]

    @router.get("/{batch_id}/usage", response_model=UsageSummary)
    async def usage(batch_id: str, owner: Owner) -> UsageSummary:
        with thread_errors():
            service = await service_factory()
            batches = BatchService(service, max_batch_documents=max_batch_documents)
            manifest = await batches.summary(batch_id, owner)
            await check_branch(manifest["branch"])
            meter = ConnectionUsageService(service.repository.threads.database,
                                           resource_policy=usage_policy)
            context = UsageContext(project_id=owner.project_id, thread_id=batch_id,
                                   batch_id=batch_id)
            resource = next(item for item in meter.resource_scopes(owner.owner_id, context)
                            if item["kind"] == "batch")
            return await meter.resource_summary(resource)

    @router.get("/{batch_id}", response_model=ThreadBatchView, response_model_exclude_unset=True)
    async def status(batch_id: str, owner: Owner) -> ThreadBatchView:
        with thread_errors():
            service = await batch_service()
            manifest = await service.summary(batch_id, owner)
            await check_branch(manifest["branch"])
            return ThreadBatchView.from_wire(await service.status(batch_id, owner))

    return router
