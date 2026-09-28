"""Scoped HTTP contract for durable batches of ordinary thread jobs."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Literal, Self

from fastapi import APIRouter, Depends
from pydantic import Field, field_validator, model_validator

from ..corpus.config import CorpusPolicy
from ..extraction.candidate import ExtractionCandidate
from ..extraction.prepared import PreparedExtractionRun
from ..generation.context import CompletionSelection, PreparedRun
from ..generation.prompts import PersonalPromptChoice
from ..text_references import TextSha256
from ..threads.batches import BatchService, PrepareBatch
from ..threads.models import ModellingDraftRef, ThreadScope
from ..threads.service import ThreadService
from .thread_contracts import (
    RequestModel,
    StartAnnotation,
    thread_errors,
    thread_scope_dependency,
)
from .thread_extraction import PrepareExtraction, SavedCandidateFactory


class StartBatch(RequestModel):
    batch_id: str = Field(min_length=1, max_length=105, pattern=r"^[a-zA-Z0-9_-]+$")
    branch: str = Field(default="main", min_length=1, max_length=120)
    task: Literal["annotation", "extraction"] = "annotation"
    document_ids: list[str] = Field(min_length=1, max_length=20)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection
    personal_prompt: PersonalPromptChoice | None = None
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
            raise ValueError("annotation batch cannot bind an extraction candidate")
        return self

    @field_validator("document_ids")
    @classmethod
    def unique_documents(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate document ID")
        if any(not item or len(item) > 120 for item in value):
            raise ValueError("invalid document ID")
        return value


def create_batch_router(
    *, project_id: str, service_factory: Callable[[], Awaitable[ThreadService]],
    prepare: Callable[[StartAnnotation, ThreadScope], Awaitable[PreparedRun]],
    check_branch: Callable[[str], Awaitable[None]],
    corpus_policy: CorpusPolicy | Callable[[str], bool] | None = None,
    saved_candidate: SavedCandidateFactory | None = None,
    prepare_extraction: PrepareExtraction | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/thread-batches", tags=["thread batches"])
    scope = thread_scope_dependency(project_id=project_id, corpus_policy=corpus_policy)

    async def batch_service() -> BatchService:
        return BatchService(await service_factory())

    Owner = Annotated[ThreadScope, Depends(scope)]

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

            return await service.start(
                batch_id=body.batch_id, scope=owner, branch=body.branch,
                intent=body.intent, document_ids=body.document_ids,
                selection=body.selection, personal_prompt=body.personal_prompt,
                prepare=item_preparer, task=body.task,
                model_draft=body.model_draft, candidate_sha256=body.candidate_sha256,
            )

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
