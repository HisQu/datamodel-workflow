"""Validated stored thread envelopes; workflow payload codecs retain body ownership."""

from __future__ import annotations

import json
from datetime import datetime
from collections.abc import Mapping
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..errors import IntegrityViolation, stored_data_errors
from ..text_references import DocumentRef, ReferenceId, TextSha256
from .models import Attempt, Draft, ModellingDraftRef, Status, ThreadScope


class StoredEnvelope(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="allow")


class DraftPointer(StoredEnvelope):
    item_id: ReferenceId
    revision: int = Field(ge=1)


class StageReviewGate(StoredEnvelope):
    attempt_id: ReferenceId
    stage_id: ReferenceId
    checkpoint_item_id: ReferenceId
    checkpoint_sha256: TextSha256


class ContinuationPointer(StoredEnvelope):
    thread_id: ReferenceId
    revision: int = Field(ge=1)


class CheckpointHead(StoredEnvelope):
    item_id: ReferenceId
    checkpoint_sha256: TextSha256
    ordinal: int = Field(ge=0)


class WorkState(StoredEnvelope):
    # The owning prepared_run/audit_modelling_run codecs validate frozen contents.
    # Inbox and scheduler envelope reads must not reinterpret archived workflows.
    prepared: dict[str, Any]
    not_before: datetime
    deadline: datetime
    deferrals: int = Field(ge=0)
    token: ReferenceId | None
    ready: bool
    checkpoint_head: CheckpointHead | None = None
    paused_claim_token: ReferenceId | None = None
    active_seconds_used: float = Field(default=0, ge=0)
    last_error: str | None = None

    @field_validator("prepared")
    @classmethod
    def installed_kind(cls, value: dict[str, Any]) -> dict[str, Any]:
        if value.get("kind", "annotation") not in {"annotation", "datamodel", "extraction"}:
            raise ValueError("stored work has an unknown workflow kind")
        return value


ItemKind = Literal[
    "user_message", "documents", "attempt", "draft", "status", "accepted",
    "model_review", "cq_review", "artifact_review", "extraction_review", "stage_checkpoint",
    "stage_review", "cq_decision", "carry_forward", "compaction",
]


class ThreadItemRecord(StoredEnvelope):
    storage_id: str = Field(alias="_id")
    item_id: ReferenceId
    thread_id: ReferenceId
    sequence: int = Field(ge=1)
    type: ItemKind
    body: dict[str, Any]
    created_at: datetime | None = None

    @model_validator(mode="after")
    def selected_body_contract(self) -> Self:
        if self.type == "user_message":
            if not isinstance(self.body.get("text"), str) or not self.body["text"].strip():
                raise ValueError("stored user message must contain text")
        elif self.type == "attempt":
            Attempt.model_validate_json(json.dumps({
                key: value for key, value in self.body.items() if key in Attempt.model_fields
            }))
        elif self.type == "draft":
            Draft.model_validate_json(json.dumps(self.body))
        return self

    def storage_document(self) -> dict[str, Any]:
        """Serialize only when the repository writes or returns audit item bytes."""
        return self.model_dump(mode="python", by_alias=True, exclude_unset=True)


class ThreadRecord(ThreadScope):
    model_config = ConfigDict(frozen=True, strict=True, extra="allow")

    thread_id: ReferenceId = Field(alias="_id")
    task: Literal["annotation", "datamodel", "extraction"]
    branch: ReferenceId
    documents: tuple[DocumentRef, ...]
    status: Status
    lane: Literal["interactive", "batch"]
    revision: int = Field(ge=1)
    next_sequence: int = Field(ge=2)
    current_draft: DraftPointer | None
    current_attempt_id: ReferenceId | None
    pending_item: ThreadItemRecord | None = None
    pending_stage_review: StageReviewGate | None = None
    accept_operation_id: ReferenceId | None = None
    work: WorkState | None = None
    model_draft: ModellingDraftRef | None = None
    accepted_revision: int | None = Field(default=None, ge=1)
    continuation_source: ContinuationPointer | None = None
    continuation_pending: dict[str, Any] | None = None
    initial_document_ids: tuple[ReferenceId, ...] = ()
    intent_preview: str | None = None
    message_preview: str | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("documents", "initial_document_ids", mode="before")
    @classmethod
    def stored_arrays(cls, value: Any) -> Any:
        return tuple(value) if isinstance(value, list) else value

    @field_validator("documents", mode="before")
    @classmethod
    def reference_documents(cls, value: Any) -> Any:
        if isinstance(value, (list, tuple)):
            return tuple(_reference_fields(DocumentRef, item) for item in value)
        return value

    @field_validator("model_draft", mode="before")
    @classmethod
    def reference_model_draft(cls, value: Any) -> Any:
        return _reference_fields(ModellingDraftRef, value)

    @model_validator(mode="after")
    def scoped_claim(self) -> Self:
        if any(document.project_id != self.project_id for document in self.documents):
            raise ValueError("stored thread document belongs to another project")
        if self.pending_item is not None and (
            self.pending_item.thread_id != self.thread_id
            or self.pending_item.sequence >= self.next_sequence
        ):
            raise ValueError("stored pending item differs from its thread reservation")
        if self.status == "running" and (
            self.work is None or self.work.token is None or self.current_attempt_id is None
        ):
            raise ValueError("running thread lacks its work claim")
        return self

    def require_work(self) -> WorkState:
        if self.work is None:
            raise IntegrityViolation("thread has no frozen work envelope")
        return self.work

    def require_attempt_id(self) -> str:
        if self.current_attempt_id is None:
            raise IntegrityViolation("thread has no current attempt identity")
        return self.current_attempt_id

    def require_claim_token(self) -> str:
        token = self.require_work().token
        if token is None:
            raise IntegrityViolation("thread has no execution claim token")
        return token

    def is_current_draft(self, item_id: str, revision: int) -> bool:
        return (self.current_draft is not None and self.current_draft.item_id == item_id
                and self.current_draft.revision == revision)

    def storage_document(self) -> dict[str, Any]:
        """Repository write adapter only; consumers use typed attributes."""
        value = self.model_dump(mode="python", by_alias=True, exclude_unset=True)
        value["documents"] = [document.model_dump(mode="json") for document in self.documents]
        value["initial_document_ids"] = list(self.initial_document_ids)
        return value


def stored_thread(value: dict[str, Any]) -> ThreadRecord:
    with stored_data_errors():
        return ThreadRecord.model_validate(value)


def _reference_fields(model: type[BaseModel], value: Any) -> Any:
    if isinstance(value, Mapping):
        return {name: value[name] for name in model.model_fields if name in value}
    return value


def stored_item(value: dict[str, Any]) -> ThreadItemRecord:
    with stored_data_errors():
        return ThreadItemRecord.model_validate(value)


def may_reselect_after_connection_failure(thread: ThreadRecord) -> bool:
    return (thread.status == "needs_input" and thread.current_draft is None
            and thread.work is not None and thread.work.last_error == "connection_unavailable")
