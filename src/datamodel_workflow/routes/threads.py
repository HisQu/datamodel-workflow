"""Explicit thread API for the separately owned inbox frontend and local Swagger checks."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..auth import get_authorized_user
from ..generation.context import AnnotationDraft, CompletionSelection, PreparedRun
from ..generation.prompts import PersonalPromptChoice
from ..threads.models import AcceptCommand, ThreadCreate, ThreadScope
from ..threads.repository import MongoDocument, ThreadConflict
from ..threads.service import ThreadService, prepared_run


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StartAnnotation(RequestModel):
    thread_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    document_id: str = Field(min_length=1, max_length=120)
    branch: str = Field(default="main", min_length=1, max_length=120)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection
    personal_prompt: PersonalPromptChoice | None = None
    lane: Literal["interactive", "batch"] = "interactive"


class RevisionRequest(RequestModel):
    expected_revision: int = Field(strict=True, ge=1)


class EditDraft(RevisionRequest):
    draft: AnnotationDraft

    @field_validator("draft", mode="before")
    @classmethod
    def json_draft(cls, value: Any) -> AnnotationDraft:
        return AnnotationDraft.model_validate_json(json.dumps(value))


class AcceptDraft(RequestModel):
    operation_id: str = Field(min_length=1, max_length=120)
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    expected_accepted_revision: int = Field(strict=True, ge=0)


class CopyDraft(RequestModel):
    new_thread_id: str = Field(
        min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$"
    )
    branch: str = Field(min_length=1, max_length=120)


@contextmanager
def thread_errors() -> Iterator[None]:
    try:
        yield
    except ThreadConflict as error:
        raise HTTPException(
            409,
            detail={
                "message": str(error),
                "current": jsonable_encoder(public_thread(error.current)),
            },
        ) from error
    except LookupError as error:
        raise HTTPException(404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error


def public_thread(thread: MongoDocument | None) -> MongoDocument | None:
    if thread is None:
        return None
    hidden = {"pending_item", "work", "accept_operation_id", "next_sequence"}
    result = {key: value for key, value in thread.items() if key not in hidden}
    work = thread.get("work", {})
    result.update(
        {
            "retry_at": work.get("not_before")
            if thread.get("status") == "queued"
            else None,
            "last_error": work.get("last_error"),
        }
    )
    return result


def create_thread_router(
    *,
    project_id: str,
    service_factory: Callable[[], Awaitable[ThreadService]],
    prepare: Callable[[StartAnnotation, ThreadScope], Awaitable[PreparedRun]],
    check_branch: Callable[[str], Awaitable[None]],
) -> APIRouter:
    router = APIRouter(prefix="/api/threads", tags=["reviewed annotation workflow"])

    def scope(user: dict[str, Any] = Depends(get_authorized_user)) -> ThreadScope:
        if not user.get("_id"):
            raise HTTPException(401, "Authentication required")
        return ThreadScope(project_id=project_id, owner_id=str(user["_id"]))

    @router.post("/preview")
    async def preview(
        body: StartAnnotation, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument:
        with thread_errors():
            await check_branch(body.branch)
            return (await prepare(body, owner)).model_dump(mode="json")

    @router.post("", status_code=202)
    async def start(
        body: StartAnnotation, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            await check_branch(body.branch)
            prepared = await prepare(body, owner)
            service = await service_factory()
            thread = await service.start(
                ThreadCreate(
                    **owner.model_dump(),
                    thread_id=body.thread_id,
                    task="annotation",
                    branch=body.branch,
                    documents=(prepared.document,),
                    initial_message=body.intent,
                    lane=body.lane,
                ),
                prepared,
            )
            return public_thread(thread)

    @router.get("")
    async def listing(
        after: str = "",
        limit: int = Query(default=50, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> list[MongoDocument | None]:
        service = await service_factory()
        rows = (
            await service.repository.threads.find(
                {
                    **owner.model_dump(),
                    "_id": {"$gt": after},
                }
            )
            .sort("_id", 1)
            .limit(limit)
            .to_list(limit)
        )
        return [public_thread(row) for row in rows]

    @router.get("/{thread_id}")
    async def status(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            return public_thread(await service.repository.get(thread_id, owner))

    @router.get("/{thread_id}/items")
    async def items(
        thread_id: str,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> list[MongoDocument]:
        with thread_errors():
            service = await service_factory()
            return await service.repository.items_for(
                thread_id, owner, after_sequence=after_sequence, limit=limit
            )

    @router.get("/{thread_id}/events")
    async def events(
        thread_id: str,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=200),
        owner: ThreadScope = Depends(scope),
    ) -> MongoDocument:
        """Replayable cursor events and status use the same audited thread state."""
        with thread_errors():
            service = await service_factory()
            records = await service.repository.items_for(
                thread_id, owner, after_sequence=after_sequence, limit=limit
            )
            thread = await service.repository.get(thread_id, owner)
            return {
                "thread": public_thread(thread),
                "items": records,
                "next_sequence": records[-1]["sequence"] if records else after_sequence,
            }

    @router.put("/{thread_id}/draft")
    async def edit(
        thread_id: str, body: EditDraft, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            return public_thread(
                await service.edit(
                    thread_id,
                    owner,
                    draft=body.draft,
                    expected_revision=body.expected_revision,
                )
            )

    @router.post("/{thread_id}/accept")
    async def accept(
        thread_id: str, body: AcceptDraft, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            prepared = prepared_run(thread["work"]["prepared"])
            return await service.accept(
                AcceptCommand(
                    **owner.model_dump(),
                    **body.model_dump(),
                    thread_id=thread_id,
                    document=prepared.document,
                )
            )

    @router.post("/{thread_id}/retry", status_code=202)
    async def retry(
        thread_id: str, body: RevisionRequest, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            return public_thread(
                await service.retry(
                    thread_id,
                    owner,
                    prepared_run(thread["work"]["prepared"]),
                    body.expected_revision,
                )
            )

    @router.post("/{thread_id}/copy")
    async def copy(
        thread_id: str, body: CopyDraft, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            await check_branch(body.branch)
            service = await service_factory()
            return public_thread(
                await service.copy(
                    thread_id,
                    owner,
                    new_thread_id=body.new_thread_id,
                    branch=body.branch,
                )
            )

    @router.post("/{thread_id}/{action}")
    async def action(
        thread_id: str,
        action: Literal["cancel", "reject"],
        body: RevisionRequest,
        owner: ThreadScope = Depends(scope),
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            return public_thread(
                await service.change_status(
                    thread_id,
                    owner,
                    action=action,
                    expected_revision=body.expected_revision,
                )
            )

    return router
