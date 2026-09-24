"""Shared thread HTTP commands, conflict handling and public state."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Literal

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..generation.context import AnnotationDraft, CompletionSelection
from ..generation.prompts import PersonalPromptChoice
from ..text_references import ReferenceId
from ..threads.repository import MongoDocument, ThreadConflict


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
              "initial_document_ids", "continuation_pending"}
    result = {key: value for key, value in thread.items() if key not in hidden}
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
