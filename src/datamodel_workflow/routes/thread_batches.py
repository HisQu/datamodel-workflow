"""Scoped HTTP contract for durable batches of ordinary thread jobs."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Self

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, field_validator, model_validator

from ..corpus.config import CorpusPolicy
from ..corpus.models import CorpusReadAccessDenied
from ..extraction.candidate import ExtractionCandidate
from ..extraction.prepared import PreparedExtractionRun
from ..generation.context import CompletionSelection, PreparedRun, WorkflowContextChoice
from ..generation.modelling import PreparedModellingRun
from ..generation.prompts import PersonalPromptChoice
from ..text_references import TextSha256
from ..threads.batches import BatchService, BatchTask, CheckFrozenSources, PrepareBatch
from ..threads.models import ModellingDraftRef, ThreadScope
from ..threads.service import ThreadService
from .thread_contracts import (
    RequestModel,
    StartAnnotation,
    thread_errors,
    thread_scope_dependency,
)
from .thread_extraction import PrepareExtraction, SavedCandidateFactory
from .thread_modelling import PrepareModel


class BatchRequest(RequestModel):
    branch: str = Field(default="main", min_length=1, max_length=120)
    task: BatchTask = "annotation"
    document_ids: list[str] = Field(min_length=1)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    model_draft: ModellingDraftRef | None = None
    candidate_sha256: TextSha256 | None = None

    @model_validator(mode="after")
    def task_inputs(self) -> Self:
        if self.task == "extraction":
            if self.model_draft is None or self.candidate_sha256 is None:
                raise ValueError("extraction batch requires saved modelling draft and candidate hash")
            if self.personal_prompt is not None:
                raise ValueError("extraction batch uses its pinned candidate prompt")
        elif self.model_draft is not None or self.candidate_sha256 is not None:
            raise ValueError("non-extraction batch cannot bind an extraction candidate")
        if self.task != "datamodel" and self.context_choice is not None:
            raise ValueError("context choice is only supported by a datamodel batch")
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
    max_batch_documents: int,
    check_frozen_sources: CheckFrozenSources,
) -> APIRouter:
    router = APIRouter(prefix="/api/thread-batches", tags=["thread batches"])
    scope = thread_scope_dependency(project_id=project_id, corpus_policy=corpus_policy)

    async def batch_service() -> BatchService:
        return BatchService(await service_factory(), max_batch_documents=max_batch_documents)

    Owner = Annotated[ThreadScope, Depends(scope)]

    def modelling_items(context_choice: WorkflowContextChoice | None) -> PrepareBatch:
        if prepare_model is None:
            raise ValueError("datamodel batch is not configured")

        async def prepare_item(document_id: str, branch: str, intent: str,
                               selection: CompletionSelection,
                               personal_prompt: PersonalPromptChoice | None,
                               item_scope: ThreadScope) -> PreparedModellingRun:
            return await prepare_model(
                document_ids=(document_id,), intent=intent, branch=branch,
                selection=selection, scope=item_scope, personal_prompt=personal_prompt,
                context_choice=context_choice,
            )

        return prepare_item

    @router.post("/preview")
    async def preview(body: BatchRequest, owner: Owner) -> dict[str, Any]:
        with thread_errors():
            if body.task != "datamodel":
                raise ValueError("cohort preview requires a datamodel task")
            await check_branch(body.branch)
            return await (await batch_service()).preview(
                scope=owner, branch=body.branch, intent=body.intent,
                document_ids=body.document_ids, selection=body.selection,
                personal_prompt=body.personal_prompt,
                prepare=modelling_items(body.context_choice),
            )

    @router.post("", status_code=202)
    async def start(body: StartBatch, owner: Owner) -> dict[str, Any]:
        with thread_errors():
            await check_branch(body.branch)
            service = await batch_service()

            if body.task == "annotation":
                async def prepare_annotation_item(document_id: str, branch: str, intent: str,
                                       selection: CompletionSelection,
                                       personal_prompt: PersonalPromptChoice | None,
                                       item_scope: ThreadScope) -> PreparedRun:
                    return await prepare(StartAnnotation(
                        thread_id="batch_preview", document_id=document_id,
                        branch=branch, intent=intent, selection=selection,
                        personal_prompt=personal_prompt, lane="batch",
                    ), item_scope)
                item_preparer: PrepareBatch = prepare_annotation_item
            elif body.task == "datamodel":
                item_preparer = modelling_items(body.context_choice)
            else:
                if saved_candidate is None or prepare_extraction is None:
                    raise ValueError("draft extraction batch is not configured")
                assert body.model_draft is not None and body.candidate_sha256 is not None
                draft = body.model_draft
                expected_candidate = body.candidate_sha256
                candidate_factory = saved_candidate
                extraction_factory = prepare_extraction
                candidate: ExtractionCandidate | None = None

                async def prepare_extraction_item(document_id: str, branch: str, intent: str,
                                       selection: CompletionSelection,
                                       personal_prompt: PersonalPromptChoice | None,
                                       item_scope: ThreadScope) -> PreparedExtractionRun:
                    nonlocal candidate
                    if candidate is None:
                        candidate = await candidate_factory(
                            service.service, item_scope, draft, branch,
                        )
                        if candidate.candidate_sha256 != expected_candidate:
                            raise ValueError("saved modelling candidate changed; refresh its hash")
                    return await extraction_factory(
                        item_scope, candidate, document_id, intent, selection,
                    )
                item_preparer = prepare_extraction_item

            try:
                return await service.start(
                    batch_id=body.batch_id, scope=owner, branch=body.branch,
                    intent=body.intent, document_ids=body.document_ids,
                    selection=body.selection, personal_prompt=body.personal_prompt,
                    prepare=item_preparer, task=body.task,
                    model_draft=body.model_draft, candidate_sha256=body.candidate_sha256,
                    context_choice=body.context_choice,
                    expected_prepared_sha256=body.expected_prepared_sha256,
                    check_frozen_sources=check_frozen_sources,
                )
            except CorpusReadAccessDenied as error:
                raise HTTPException(403, str(error)) from error

    @router.get("")
    async def listing(owner: Owner, branch: str) -> list[dict[str, Any]]:
        with thread_errors():
            await check_branch(branch)
            return await (await batch_service()).list_for(owner, branch)

    @router.get("/{batch_id}")
    async def status(batch_id: str, owner: Owner) -> dict[str, Any]:
        with thread_errors():
            service = await batch_service()
            manifest = await service.summary(batch_id, owner)
            await check_branch(manifest["branch"])
            return await service.status(batch_id, owner)

    return router
