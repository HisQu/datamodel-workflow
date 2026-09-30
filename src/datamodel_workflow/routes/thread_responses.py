"""Explicit public thread views; persisted worker state is never a response schema."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Literal, overload

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from ..errors import stored_data_errors
from ..text_references import DocumentRef, ReferenceId, TextSha256
from ..threads.models import ModellingDraftRef, Status, ThreadScope
from ..threads.repository import MongoDocument
from ..threads.records import ItemKind, ThreadItemRecord, ThreadRecord


class PublicReference(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", from_attributes=True)


class CurrentDraftView(PublicReference):
    item_id: ReferenceId
    revision: int


class StageReviewGateView(PublicReference):
    attempt_id: ReferenceId
    stage_id: ReferenceId
    checkpoint_item_id: ReferenceId
    checkpoint_sha256: TextSha256


class ContinuationSourceView(PublicReference):
    thread_id: ReferenceId
    revision: int


def _reference_fields(model: type[BaseModel], value: Any) -> Any:
    """Retain a shared reference contract without accepting storage-only additions."""
    if isinstance(value, Mapping):
        return {key: value[key] for key in model.model_fields if key in value}
    return value


class PublicThreadView(ThreadScope):
    model_config = ConfigDict(frozen=True, extra="ignore")

    thread_id: ReferenceId = Field(alias="_id")
    task: Literal["annotation", "datamodel", "extraction"]
    branch: str
    documents: list[DocumentRef]
    status: Status
    lane: Literal["interactive", "batch"]
    revision: int
    current_draft: CurrentDraftView | None
    current_attempt_id: str | None
    created_at: datetime
    updated_at: datetime
    intent_preview: str | None = None
    message_preview: str | None = None
    model_draft: ModellingDraftRef | None = None
    accepted_revision: int | None = None
    continuation_source: ContinuationSourceView | None = None
    pending_stage_review: StageReviewGateView | None = None
    continuation_incomplete: bool = False
    retry_at: datetime | None = None
    last_error: str | None = None

    @field_validator("documents", mode="before")
    @classmethod
    def public_documents(cls, value: Any) -> Any:
        if isinstance(value, (list, tuple)):
            return [_reference_fields(DocumentRef, item) for item in value]
        return value

    @field_validator("model_draft", mode="before")
    @classmethod
    def public_model_draft(cls, value: Any) -> Any:
        return _reference_fields(ModellingDraftRef, value)

    @field_serializer("created_at", "updated_at", when_used="json")
    def timestamp(self, value: datetime) -> str:
        # Match the established FastAPI datetime wire representation, including
        # naive UTC values returned by PyMongo.
        return value.isoformat()

    @field_serializer("retry_at", when_used="json")
    def optional_timestamp(self, value: datetime | None) -> str | None:
        return self.timestamp(value) if value is not None else None


class PublicThreadItemView(PublicReference):
    model_config = ConfigDict(frozen=True, extra="ignore", from_attributes=True, populate_by_name=True)

    storage_id: str = Field(alias="_id")
    item_id: ReferenceId
    thread_id: ReferenceId
    sequence: int
    type: ItemKind
    body: MongoDocument
    created_at: datetime | None = None

    @field_serializer("created_at", when_used="json")
    def timestamp(self, value: datetime | None) -> str | None:
        return value.isoformat() if value is not None else None


class ThreadEventsView(PublicReference):
    thread: PublicThreadView
    items: list[PublicThreadItemView]
    next_sequence: int


class DraftExtractionThreadView(PublicReference):
    thread: PublicThreadView
    authority: Literal["draft"]
    release_authorized: Literal[False]


class ProvenanceView(PublicReference):
    format: Literal["nt"]
    sha256: TextSha256
    content: str


def public_item(item: ThreadItemRecord) -> MongoDocument:
    """Serialize the public envelope; its opaque body keeps its owning codec."""
    with stored_data_errors():
        return PublicThreadItemView.model_validate(item).model_dump(
            mode="python", by_alias=True, exclude_unset=True,
        )


@overload
def public_thread(thread: ThreadRecord) -> MongoDocument: ...


@overload
def public_thread(thread: None) -> None: ...


def public_thread(thread: ThreadRecord | None) -> MongoDocument | None:
    """Project known public fields, preserving omission and derived display state."""
    if thread is None:
        return None
    with stored_data_errors():
        selected = {
            field.alias or name: getattr(thread, name)
            for name, field in PublicThreadView.model_fields.items()
            if name in thread.model_fields_set
        }
        work = thread.work
        selected.update({
            "pending_stage_review": thread.pending_stage_review,
            "continuation_incomplete": thread.continuation_pending is not None,
            "retry_at": work.not_before if work is not None and thread.status == "queued" else None,
            "last_error": work.last_error if work is not None else None,
        })
        return PublicThreadView.model_validate(selected).model_dump(
            mode="python", by_alias=True, exclude_unset=True,
        )
