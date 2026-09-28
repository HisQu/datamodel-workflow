"""Shared thread HTTP commands, conflict handling and public state."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any, Literal

from fastapi import Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..auth import get_authorized_user
from ..corpus.config import CorpusPolicy
from ..corpus.models import CorpusReadAccessDenied
from ..generation.context import AnnotationDraft, CompletionSelection, WorkflowContextChoice
from ..generation.prompts import PersonalPromptChoice
from ..text_references import ReferenceId
from ..threads.models import ModellingDraftRef, ThreadScope
from ..threads.repository import MongoDocument, ThreadConflict


def thread_scope_dependency(
    *, project_id: str,
    corpus_policy: CorpusPolicy | Callable[[str], bool] | None = None,
) -> Callable[..., ThreadScope]:
    """Authorize the whole thread HTTP boundary before any route source I/O."""

    def scope(user: Annotated[dict[str, Any], Depends(get_authorized_user)]) -> ThreadScope:
        if not user.get("_id"):
            raise HTTPException(401, "Authentication required")
        owner_id = str(user["_id"])
        if (corpus_policy is not None and not (
            corpus_policy(owner_id) if callable(corpus_policy)
            else corpus_policy.allows_read(owner_id)
        )):
            raise HTTPException(403, "Corpus read access denied")
        return ThreadScope(project_id=project_id, owner_id=owner_id)

    return scope


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StartAnnotation(RequestModel):
    thread_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    document_id: str = Field(min_length=1, max_length=120)
    branch: str = Field(default="main", min_length=1, max_length=120)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    lane: Literal["interactive", "batch"] = "interactive"


class StartIntent(RequestModel):
    thread_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    document_ids: list[ReferenceId] = Field(default_factory=list, max_length=20)
    branch: str = Field(default="main", min_length=1, max_length=120)
    intent: str = Field(min_length=1, max_length=16000)
    task: Literal["annotation", "datamodel", "extraction"] = "annotation"
    model_draft: ModellingDraftRef | None = None

    @model_validator(mode="after")
    def source_task_needs_document(self) -> StartIntent:
        if self.model_draft is not None and self.task != "extraction":
            raise ValueError("only extraction intents can bind a modelling draft")
        if self.task != "datamodel" and not self.document_ids:
            raise ValueError("source thread requires a linked document")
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
    refresh_document_ids: list[ReferenceId] = Field(default_factory=list, max_length=20)

    @field_validator("document_ids", "refresh_document_ids")
    @classmethod
    def unique_documents(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate document ID")
        return value

    @model_validator(mode="after")
    def refreshed_documents_are_selected(self) -> ReplaceDocuments:
        if not set(self.refresh_document_ids).issubset(self.document_ids):
            raise ValueError("refreshed documents must remain linked")
        return self


class RunAnnotation(RevisionRequest):
    target_document_id: str = Field(min_length=1, max_length=120)
    selection: CompletionSelection
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    expected_prepared_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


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
    except CorpusReadAccessDenied as error:
        raise HTTPException(403, detail="Corpus read access denied") from error
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error


def public_thread(thread: MongoDocument | None) -> MongoDocument | None:
    if thread is None:
        return None
    hidden = {"pending_item", "work", "pending_stage_review", "accept_operation_id", "next_sequence",
              "initial_document_ids", "continuation_pending"}
    result = {key: value for key, value in thread.items() if key not in hidden}
    gate = thread.get("pending_stage_review")
    result["pending_stage_review"] = (
        {key: gate[key] for key in (
            "attempt_id", "stage_id", "checkpoint_item_id", "checkpoint_sha256",
        )} if gate else None
    )
    result["continuation_incomplete"] = thread.get("continuation_pending") is not None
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
