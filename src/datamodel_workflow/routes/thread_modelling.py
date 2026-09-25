"""Small modelling commands using the same authorization, queue and audit history."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, field_validator

from ..generation.context import CompletionSelection, WorkflowContextChoice
from ..generation.modelling import PreparedModellingRun
from ..generation.prompts import PersonalPromptChoice
from ..text_references import ReferenceId
from ..threads.models import ThreadScope
from ..threads.modelling import (
    bind_modelling_turn, continue_modelling, enqueue_modelling, modelling_context,
    review_modelling,
)
from ..threads.repository import MongoDocument, ThreadConflict
from ..threads.prepared import prepared_documents
from ..threads.run_preview import prepared_input_sha256, prepared_preview
from ..threads.service import ThreadService
from .thread_contracts import RevisionRequest, public_thread, thread_errors


class PrepareModel(Protocol):
    async def __call__(
        self, *, document_ids: tuple[str, ...], intent: str, branch: str,
        selection: CompletionSelection, scope: ThreadScope,
        personal_prompt: PersonalPromptChoice | None,
        context_choice: WorkflowContextChoice | None = None,
    ) -> PreparedModellingRun: ...


class RunModel(RevisionRequest):
    selection: CompletionSelection
    document_ids: list[ReferenceId] = Field(min_length=1, max_length=20)
    intent_item_id: str = Field(min_length=1, max_length=120)
    prior_draft_item_id: str | None = Field(default=None, min_length=1, max_length=120)
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    expected_prepared_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @field_validator("document_ids")
    @classmethod
    def unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate selected document ID")
        return value


class ReviewModel(RevisionRequest):
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    decision: Literal["reviewed", "changes_requested"]


def create_modelling_router(
    *, scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]], prepare: PrepareModel | None,
) -> APIRouter:
    router = APIRouter()

    async def prepared_turn(
        thread_id: str, body: RunModel, owner: ThreadScope,
    ) -> tuple[ThreadService, PreparedModellingRun]:
        service = await service_factory()
        thread, intent, correction, prior = await modelling_context(
            service, thread_id, owner, expected_revision=body.expected_revision,
            intent_item_id=body.intent_item_id, prior_draft_item_id=body.prior_draft_item_id,
        )
        await check_branch(thread["branch"])
        if not set(body.document_ids) <= {doc["document_id"] for doc in thread["documents"]}:
            raise ValueError("select only documents linked to this thread")
        if prepare is None:
            raise HTTPException(503, "Modelling snapshot and prompt are not configured")
        options = ({"context_choice": body.context_choice}
                   if body.context_choice is not None else {})
        base = await prepare(
            document_ids=tuple(body.document_ids), intent=intent, branch=thread["branch"],
            selection=body.selection, scope=owner, personal_prompt=body.personal_prompt,
            **options,
        )
        prepared = bind_modelling_turn(base, correction=correction, prior=prior)
        if any(doc.model_dump(mode="json") not in thread["documents"]
               for doc in prepared_documents(prepared)):
            raise ThreadConflict("source changed since the thread linked it", thread)
        return service, prepared

    @router.post("/{thread_id}/model-preview")
    async def model_preview(
        thread_id: str, body: RunModel, owner: ThreadScope = Depends(scope),
    ) -> dict[str, object]:
        with thread_errors():
            _, prepared = await prepared_turn(thread_id, body, owner)
            return prepared_preview(prepared)

    @router.post("/{thread_id}/model", status_code=202)
    async def model(
        thread_id: str, body: RunModel, owner: ThreadScope = Depends(scope),
    ) -> MongoDocument | None:
        with thread_errors():
            service, prepared = await prepared_turn(thread_id, body, owner)
            if (body.expected_prepared_sha256 is not None
                    and prepared_input_sha256(prepared) != body.expected_prepared_sha256):
                raise ThreadConflict("prepared model changed since preview")
            return public_thread(await enqueue_modelling(
                service, thread_id, owner, prepared=prepared,
                expected_revision=body.expected_revision, intent_item_id=body.intent_item_id,
            ))

    async def authorized_service(thread_id: str, owner: ThreadScope) -> ThreadService:
        service = await service_factory()
        thread = await service.repository.get(thread_id, owner)
        await check_branch(thread["branch"])
        return service

    @router.post("/{thread_id}/continue")
    async def continue_thread(
        thread_id: str, body: RevisionRequest, owner: ThreadScope = Depends(scope),
    ) -> MongoDocument | None:
        with thread_errors():
            service = await authorized_service(thread_id, owner)
            return public_thread(await continue_modelling(
                service, thread_id, owner, body.expected_revision,
            ))

    @router.post("/{thread_id}/review")
    async def review(
        thread_id: str, body: ReviewModel, owner: ThreadScope = Depends(scope),
    ) -> MongoDocument | None:
        with thread_errors():
            service = await authorized_service(thread_id, owner)
            return public_thread(await review_modelling(
                service, thread_id, owner, **body.model_dump(),
            ))

    return router
