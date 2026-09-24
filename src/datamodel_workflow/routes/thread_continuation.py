"""Scoped compaction and continuation commands over the existing thread audit."""
# ruff: noqa: B008 -- FastAPI dependency injection requires Depends defaults.

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, cast

from fastapi import APIRouter, Depends
from pydantic import Field

from ..text_references import DocumentRef
from ..threads.carry_forward import carry_forward
from ..threads.context_items import context_items
from ..threads.models import ThreadCreate, ThreadScope
from ..threads.repository import MongoDocument, ThreadConflict
from ..threads.service import ThreadService
from .thread_contracts import RevisionRequest, public_thread, thread_errors


class CompactThread(RevisionRequest):
    operation_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")


class ContinueInNewThread(RevisionRequest):
    new_thread_id: str = Field(
        min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$"
    )


async def _context(
    service: ThreadService, thread_id: str, owner: ThreadScope
) -> tuple[MongoDocument, dict[str, Any]]:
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

    @router.get("/{thread_id}/continuation-preview")
    async def preview(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> dict[str, object]:
        with thread_errors():
            service = await service_factory()
            thread, context = await _context(service, thread_id, owner)
            await check_branch(thread["branch"])
            return context

    @router.post("/{thread_id}/compact")
    async def compact(
        thread_id: str, body: CompactThread, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            thread, context = await _context(service, thread_id, owner)
            await check_branch(thread["branch"])
            existing = await service.repository.items.find_one(
                {
                    "thread_id": thread_id,
                    "item_id": body.operation_id,
                    "type": "compaction",
                }
            )
            if existing:
                return public_thread(thread)
            if thread["revision"] != body.expected_revision:
                raise ThreadConflict("stale thread revision", thread)
            if thread["status"] in {"queued", "running"}:
                raise ThreadConflict(
                    "finish the current attempt before compaction", thread
                )
            await service.repository._record(
                thread_id,
                owner,
                item_id=body.operation_id,
                kind="compaction",
                body={
                    "context": context,
                    "through_sequence": thread["next_sequence"] - 1,
                },
                expected_revision=body.expected_revision,
                required={"status": thread["status"], "accept_operation_id": None},
            )
            return public_thread(await service.repository.get(thread_id, owner))

    @router.post("/{thread_id}/continue-in-new-thread", status_code=201)
    async def continue_new(
        thread_id: str, body: ContinueInNewThread, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            repository = service.repository
            source, context = await _context(service, thread_id, owner)
            await check_branch(source["branch"])
            if source["task"] != "datamodel":
                raise ThreadConflict(
                    "new-thread continuation needs a modelling thread", source
                )
            if body.new_thread_id == thread_id:
                raise ValueError("new thread ID must differ from source")
            existing = await repository.threads.find_one(
                repository._scope(body.new_thread_id, owner)
            )
            carry_id = f"{body.new_thread_id}:carry"
            if existing is not None:
                await repository.recover_item(body.new_thread_id, owner)
                existing = await repository.get(body.new_thread_id, owner)
                carried = await repository.items.find_one(
                    {
                        "thread_id": body.new_thread_id,
                        "item_id": carry_id,
                        "type": "carry_forward",
                    }
                )
                if (
                    carried is not None
                    and carried["body"].get("source_thread_id") == thread_id
                    and carried["body"].get("source_revision") == body.expected_revision
                ):
                    return public_thread(existing)
                if existing.get("continuation_source") != {
                    "thread_id": thread_id,
                    "revision": body.expected_revision,
                }:
                    raise ThreadConflict(
                        "new thread ID already belongs to another continuation",
                        existing,
                    )
                pending_context = existing.get("continuation_pending")
                if pending_context is None:
                    raise ThreadConflict("continuation audit is incomplete", existing)
                context = cast(dict[str, Any], pending_context)
            elif source["revision"] != body.expected_revision:
                raise ThreadConflict("stale thread revision", source)
            if existing is None:
                if source["status"] in {"queued", "running"}:
                    raise ThreadConflict(
                        "finish the current attempt before continuing", source
                    )
                original = context["original_intent"]
                existing = await repository.create(
                    ThreadCreate(
                        **owner.model_dump(),
                        thread_id=body.new_thread_id,
                        task="datamodel",
                        branch=source["branch"],
                        documents=tuple(
                            DocumentRef.model_validate(doc)
                            for doc in context["source_refs"]
                        ),
                        initial_message=original["text"],
                        initial_status="queued",
                    ),
                    continuation=(thread_id, body.expected_revision, context),
                )
                carried = await repository.items.find_one(
                    {
                        "thread_id": body.new_thread_id,
                        "item_id": carry_id,
                        "type": "carry_forward",
                    }
                )
                if carried is not None:
                    if (
                        carried["body"].get("source_thread_id") == thread_id
                        and carried["body"].get("source_revision")
                        == body.expected_revision
                    ):
                        return public_thread(existing)
                    raise ThreadConflict("continuation identity changed", existing)
            await repository._record(
                body.new_thread_id,
                owner,
                item_id=carry_id,
                kind="carry_forward",
                body={
                    "source_thread_id": thread_id,
                    "source_revision": body.expected_revision,
                    "context": context,
                },
                expected_revision=existing["revision"],
                changes={"status": "needs_input"},
                required={
                    "status": "queued",
                    "continuation_source": {
                        "thread_id": thread_id,
                        "revision": body.expected_revision,
                    },
                },
            )
            await repository.threads.update_one(
                repository._scope(body.new_thread_id, owner),
                {"$unset": {"continuation_pending": ""}},
            )
            return public_thread(await repository.get(body.new_thread_id, owner))

    return router
