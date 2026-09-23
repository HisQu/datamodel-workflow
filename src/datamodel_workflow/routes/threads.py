"""Explicit thread API for the separately owned inbox frontend and local Swagger checks."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..auth import get_authorized_user
from ..generation.context import AnnotationDraft, CompletionSelection, PreparedRun
from ..generation.prompts import PersonalPromptChoice
from ..text_references import DocumentRef, ReferenceId
from ..threads.models import AcceptCommand, Status, ThreadCreate, ThreadScope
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


class StartIntent(RequestModel):
    thread_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    document_ids: list[ReferenceId] = Field(default_factory=list, max_length=20)
    branch: str = Field(default="main", min_length=1, max_length=120)
    intent: str = Field(min_length=1, max_length=16000)
    task: Literal["annotation", "datamodel"] = "annotation"

    @model_validator(mode="after")
    def annotation_needs_document(self) -> StartIntent:
        if self.task == "annotation" and not self.document_ids:
            raise ValueError("annotation thread requires a linked document")
        return self

    @field_validator("document_ids")
    @classmethod
    def unique_documents(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate document ID")
        return value


class RevisionRequest(RequestModel):
    expected_revision: int = Field(strict=True, ge=1)


class ReplaceDocuments(RevisionRequest):
    document_ids: list[ReferenceId] = Field(max_length=20)

    @field_validator("document_ids")
    @classmethod
    def unique_documents(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate document ID")
        return value


class RunAnnotation(RevisionRequest):
    target_document_id: str = Field(min_length=1, max_length=120)
    selection: CompletionSelection
    personal_prompt: PersonalPromptChoice | None = None


class AddMessage(RevisionRequest):
    message_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    text: str = Field(min_length=1, max_length=16000)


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
    hidden = {"pending_item", "work", "accept_operation_id", "next_sequence",
              "initial_document_ids"}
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
    load_documents: Callable[[list[str], ThreadScope], Awaitable[tuple[DocumentRef, ...]]] | None = None,
    corpus_id: str = "rg",
    capabilities: Callable[[], dict[str, object]] | None = None,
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

    @router.post("/intents", status_code=201)
    async def start_intent(
        body: StartIntent, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            await check_branch(body.branch)
            service = await service_factory()
            existing = await service.repository.find_existing_intent(
                body.thread_id, owner, task=body.task, branch=body.branch,
                document_ids=body.document_ids, initial_message=body.intent,
            )
            if existing is not None:
                return public_thread(existing)
            if load_documents is None:
                raise HTTPException(503, "Source document loader unavailable")
            documents = await load_documents(body.document_ids, owner)
            return public_thread(await service.repository.create(ThreadCreate(
                **owner.model_dump(), thread_id=body.thread_id,
                task=body.task, branch=body.branch,
                documents=documents, initial_message=body.intent,
                initial_status="needs_input",
            )))

    @router.get("/capabilities")
    async def get_capabilities(
        owner: ThreadScope = Depends(scope),
    ) -> dict[str, object]:
        _ = owner
        return capabilities() if capabilities is not None else {
            "can_save_intent": load_documents is not None,
            "annotation_ready": False,
            "datamodel_generation_ready": False,
            "reasons": ["configuration_unavailable"],
            "stages": {"intent": load_documents is not None, "annotation": False,
                       "datamodel": False},
        }

    @router.get("")
    async def listing(
        after: str = "",
        limit: int = Query(default=50, ge=1, le=200),
        branch: str | None = None,
        document_id: str | None = None,
        status: Status | None = None,
        q: str | None = Query(default=None, max_length=120),
        owner: ThreadScope = Depends(scope),
    ) -> list[MongoDocument | None]:
        with thread_errors():
            service = await service_factory()
            rows = await service.repository.list_for(
                owner, corpus_id=corpus_id, after=after, limit=limit,
                branch=branch, document_id=document_id, status=status, q=q,
            )
            return [public_thread(row) for row in rows]

    @router.get("/{thread_id}")
    async def status(
        thread_id: str, owner: ThreadScope = Depends(scope)
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            return public_thread(await service.repository.get(thread_id, owner))

    @router.put("/{thread_id}/documents")
    async def replace_documents(
        thread_id: str, body: ReplaceDocuments,
        owner: ThreadScope = Depends(scope),
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            if thread["revision"] != body.expected_revision:
                raise ThreadConflict("stale thread revision", thread)
            await check_branch(thread["branch"])
            if load_documents is None:
                raise HTTPException(503, "Source document loader unavailable")
            old = {doc["document_id"]: DocumentRef.model_validate(doc)
                   for doc in thread["documents"]}
            new_ids = [identifier for identifier in body.document_ids if identifier not in old]
            loaded = await load_documents(new_ids, owner) if new_ids else ()
            new = {doc.document_id: doc for doc in loaded}
            documents = tuple((old | new)[identifier] for identifier in body.document_ids)
            return public_thread(await service.repository.replace_documents(
                thread_id, owner, documents, body.expected_revision,
            ))

    @router.post("/{thread_id}/messages")
    async def add_message(
        thread_id: str, body: AddMessage,
        owner: ThreadScope = Depends(scope),
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread["branch"])
            await service.repository.add_message(
                thread_id, owner, body.text, body.expected_revision,
                item_id=body.message_id, notes_only=True,
            )
            return public_thread(await service.repository.get(thread_id, owner))

    @router.post("/{thread_id}/run", status_code=202)
    async def run_saved(
        thread_id: str, body: RunAnnotation,
        owner: ThreadScope = Depends(scope),
    ) -> MongoDocument | None:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            if thread["revision"] != body.expected_revision:
                raise ThreadConflict("stale thread revision", thread)
            if thread["task"] != "annotation":
                raise ThreadConflict("datamodel generation is unavailable", thread)
            if thread["status"] != "needs_input" or thread.get("work"):
                raise ThreadConflict("saved intent already has an annotation run", thread)
            await check_branch(thread["branch"])
            targets = [doc for doc in thread["documents"]
                       if doc["document_id"] == body.target_document_id]
            if len(targets) != 1:
                raise ValueError("target document is not linked to this thread")
            items = await service.repository.items_for(thread_id, owner, limit=1000)
            if not items or items[0]["type"] != "user_message":
                raise ThreadConflict("initial intent item is missing", thread)
            if len(items) == 1000 and await service.repository.items_for(
                thread_id, owner, after_sequence=items[-1]["sequence"], limit=1
            ):
                raise ThreadConflict("thread exceeds the first-run item limit", thread)
            intent = "\n\n".join(item["body"]["text"] for item in items
                                  if item["type"] == "user_message")
            if len(intent) > 16000:
                raise ThreadConflict("saved intent exceeds the annotation input limit", thread)
            prepared = await prepare(StartAnnotation(
                thread_id=thread_id,
                document_id=body.target_document_id,
                branch=thread["branch"],
                intent=intent,
                selection=body.selection,
                personal_prompt=body.personal_prompt,
                lane=thread["lane"],
            ), owner)
            if prepared.document.model_dump(mode="json") != targets[0]:
                raise ThreadConflict("source changed since the thread linked it", thread)
            return public_thread(await service.retry(
                thread_id, owner, prepared, body.expected_revision,
            ))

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
            if not thread.get("work"):
                raise HTTPException(409, "Thread has no prepared annotation run")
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
            if not thread.get("work"):
                raise HTTPException(409, "Thread has no prepared annotation run")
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
