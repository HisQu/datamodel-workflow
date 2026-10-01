"""Scoped compaction and continuation commands over the existing thread audit."""

from __future__ import annotations

from ..threads.repository import AuditItem

from datamodel_workflow.core.errors import InvalidRequest

from collections.abc import Awaitable, Callable
from ..threads.context_models import CarryContext

from fastapi import APIRouter, Depends
from pydantic import Field

from ..threads.carry_forward import carry_forward
from ..threads.context_items import context_items
from ..threads.extraction_handoff import extraction_exception_context
from ..threads.fork import fork_thread
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.records import ThreadRecord
from ..threads.repository import ThreadConflict
from ..threads.service import ThreadService
from .thread_contracts import RevisionRequest, public_thread, thread_errors
from .thread_responses import ContinuationPreview, PublicThreadView


class CompactThread(RevisionRequest):
    operation_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")


class ContinueInNewThread(RevisionRequest):
    new_thread_id: str = Field(
        min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$"
    )


class ModellingException(ContinueInNewThread):
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    evidence_index: int = Field(strict=True, ge=0)
    reason: str = Field(min_length=1, max_length=16000)


async def _context(
    service: ThreadService, thread_id: str, owner: ThreadScope
) -> tuple[ThreadRecord, CarryContext]:
    repository = service.repository
    await repository.recover_item(thread_id, owner)
    thread = await repository.get(thread_id, owner)
    items = await context_items(repository, thread, owner)
    return thread, carry_forward(thread, items)


def create_continuation_router(
    *,
    scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]],
) -> APIRouter:
    router = APIRouter()

    @router.get("/{thread_id}/continuation-preview", response_model=ContinuationPreview)
    async def preview(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> ContinuationPreview:
        with thread_errors():
            service = await service_factory()
            thread, context = await _context(service, thread_id, owner)
            await check_branch(thread.branch)
            return ContinuationPreview.model_validate(context)

    @router.post(
        "/{thread_id}/compact",
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def compact(
        thread_id: str, body: CompactThread, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with thread_errors():
            service = await service_factory()
            thread, context = await _context(service, thread_id, owner)
            await check_branch(thread.branch)
            existing = await service.repository.item_for(thread, body.operation_id)
            if existing is not None and existing.type == "compaction":
                return public_thread(thread)
            if existing is not None:
                raise ThreadConflict("compaction operation ID was reused", thread)
            if thread.revision != body.expected_revision:
                raise ThreadConflict("stale thread revision", thread)
            if thread.status in {"queued", "running"}:
                raise ThreadConflict(
                    "finish the current attempt before compaction", thread
                )
            await service.repository.record_item(
                thread_id,
                owner,
                item=AuditItem(
                    item_id=body.operation_id,
                    kind="compaction",
                    body={
                        "context": context.model_dump(mode="json"),
                        "through_sequence": thread.next_sequence - 1,
                    },
                ),
                expected_revision=body.expected_revision,
                required={"status": thread.status, "accept_operation_id": None},
            )
            return public_thread(await service.repository.get(thread_id, owner))

    @router.post(
        "/{thread_id}/continue-in-new-thread",
        status_code=201,
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def continue_new(
        thread_id: str, body: ContinueInNewThread, owner: ThreadScope = Depends(scope)
    ) -> PublicThreadView:
        with thread_errors():
            service = await service_factory()
            source, context = await _context(service, thread_id, owner)
            await check_branch(source.branch)
            if source.task != "datamodel":
                raise ThreadConflict(
                    "new-thread continuation needs a modelling thread", source
                )
            if body.new_thread_id == thread_id:
                raise InvalidRequest(
                    "new thread ID must differ from source",
                    code="thread.continuation.id_collision",
                )
            request = ThreadCreate(
                **owner.model_dump(),
                thread_id=body.new_thread_id,
                task="datamodel",
                branch=source.branch,
                documents=context.source_refs,
                initial_message=context.original_intent.text,
                initial_status="queued",
            )
            return public_thread(
                await fork_thread(
                    service,
                    source,
                    owner,
                    source_revision=body.expected_revision,
                    new_thread_id=body.new_thread_id,
                    request=request,
                    context=context,
                )
            )

    @router.post(
        "/{thread_id}/modelling-exception",
        status_code=201,
        response_model=PublicThreadView,
        response_model_exclude_unset=True,
    )
    async def modelling_exception(
        thread_id: str,
        body: ModellingException,
        owner: ThreadScope = Depends(scope),
    ) -> PublicThreadView:
        with thread_errors():
            if body.new_thread_id == thread_id:
                raise InvalidRequest(
                    "new thread ID must differ from source",
                    code="thread.continuation.id_collision",
                )
            service = await service_factory()
            repository = service.repository
            await repository.recover_item(thread_id, owner)
            source = await repository.get(thread_id, owner)
            await check_branch(source.branch)
            identity: dict[str, object] = {
                "source_thread_id": thread_id,
                "source_revision": body.expected_revision,
                "draft_item_id": body.draft_item_id,
                "draft_revision": body.draft_revision,
                "evidence_index": body.evidence_index,
                "reason": body.reason.strip(),
            }
            existing = await repository.threads.find_one(
                repository._scope(body.new_thread_id, owner)
            )
            request: ThreadCreate | None = None
            context: CarryContext | None = None
            if existing is None:
                if source.revision != body.expected_revision:
                    raise ThreadConflict("stale thread revision", source)
                request, context = await extraction_exception_context(
                    repository,
                    source,
                    owner,
                    new_thread_id=body.new_thread_id,
                    draft_item_id=body.draft_item_id,
                    draft_revision=body.draft_revision,
                    evidence_index=body.evidence_index,
                    reason=body.reason,
                )
            return public_thread(
                await fork_thread(
                    service,
                    source,
                    owner,
                    source_revision=body.expected_revision,
                    new_thread_id=body.new_thread_id,
                    request=request,
                    context=context,
                    exception_identity=identity,
                )
            )

    return router
