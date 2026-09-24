"""Scoped HTTP contract for durable batches of ordinary thread jobs."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, field_validator

from ..auth import get_authorized_user
from ..generation.context import CompletionSelection, PreparedRun
from ..generation.prompts import PersonalPromptChoice
from ..threads.batches import BatchService
from ..threads.models import ThreadScope
from ..threads.service import ThreadService
from .thread_contracts import RequestModel, StartAnnotation, thread_errors


class StartBatch(RequestModel):
    batch_id: str = Field(min_length=1, max_length=105, pattern=r"^[a-zA-Z0-9_-]+$")
    branch: str = Field(default="main", min_length=1, max_length=120)
    task: str = "annotation"
    document_ids: list[str] = Field(min_length=1, max_length=20)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection
    personal_prompt: PersonalPromptChoice | None = None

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
) -> APIRouter:
    router = APIRouter(prefix="/api/thread-batches", tags=["thread batches"])

    def scope(user: Annotated[dict[str, Any], Depends(get_authorized_user)]) -> ThreadScope:
        if not user.get("_id"):
            raise HTTPException(401, "Authentication required")
        return ThreadScope(project_id=project_id, owner_id=str(user["_id"]))

    async def batch_service() -> BatchService:
        return BatchService(await service_factory())

    Owner = Annotated[ThreadScope, Depends(scope)]

    @router.post("", status_code=202)
    async def start(body: StartBatch, owner: Owner) -> dict[str, Any]:
        with thread_errors():
            if body.task != "annotation":
                raise ValueError("batch task is not installed in the current configuration")
            await check_branch(body.branch)
            service = await batch_service()

            async def prepare_item(document_id: str, branch: str, intent: str,
                                   selection: CompletionSelection,
                                   personal_prompt: PersonalPromptChoice | None,
                                   item_scope: ThreadScope) -> PreparedRun:
                return await prepare(StartAnnotation(
                    thread_id="batch_preview", document_id=document_id,
                    branch=branch, intent=intent, selection=selection,
                    personal_prompt=personal_prompt, lane="batch",
                ), item_scope)

            return await service.start(
                batch_id=body.batch_id, scope=owner, branch=body.branch,
                intent=body.intent, document_ids=body.document_ids,
                selection=body.selection, personal_prompt=body.personal_prompt,
                prepare=prepare_item,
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

    @router.post("/{batch_id}/retry-scheduling", status_code=202)
    async def retry_scheduling(batch_id: str, owner: Owner) -> dict[str, Any]:
        with thread_errors():
            service = await batch_service()
            manifest = await service.summary(batch_id, owner)
            await check_branch(manifest["branch"])
            return await service.retry_scheduling(batch_id, owner)

    return router
