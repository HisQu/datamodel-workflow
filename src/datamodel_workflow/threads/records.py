"""Validated stored thread envelopes; workflow payload codecs retain body ownership."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    TypeAdapter,
    field_validator,
    model_validator,
)

from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from datamodel_workflow.threads.models import (
    ModellingDraftRef,
    Status,
    declared_reference_fields,
)
from datamodel_workflow.core.scopes import ThreadScope
from .context_models import CarryContext
from .item_bodies import (
    AcceptedBody,
    ArtifactReviewBody,
    AttemptBody,
    CarryForwardBody,
    CompactionBody,
    CQDecisionBody,
    CQReviewBody,
    DocumentsBody,
    DraftBody,
    ExtractionReviewBody,
    ModelReviewBody,
    StageCheckpointBody,
    StageReviewBody,
    StatusBody,
    UserMessageBody,
)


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
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    attempt_item_id: ReferenceId
    not_before: datetime
    deadline: datetime
    deferrals: int = Field(ge=0)
    token: ReferenceId | None
    ready: bool
    checkpoint_head: CheckpointHead | None = None
    paused_claim_token: ReferenceId | None = None
    active_seconds_used: float = Field(default=0, ge=0)
    last_error: str | None = None


ItemKind = Literal[
    "user_message",
    "documents",
    "attempt",
    "draft",
    "status",
    "accepted",
    "model_review",
    "cq_review",
    "artifact_review",
    "extraction_review",
    "stage_checkpoint",
    "stage_review",
    "cq_decision",
    "carry_forward",
    "compaction",
]


class ItemEnvelope(StoredEnvelope):
    _stored_body: dict[str, Any] | None = PrivateAttr(default=None)
    _hydrated_body_sha256: str | None = PrivateAttr(default=None)
    storage_id: str = Field(alias="_id")
    item_id: ReferenceId
    thread_id: ReferenceId
    sequence: int = Field(ge=1)
    created_at: datetime | None = None

    @field_validator("body", mode="before", check_fields=False)
    @classmethod
    def payload_contract(cls, value: Any) -> Any:
        if isinstance(value, dict):
            return TypeAdapter(cls.model_fields["body"].annotation).validate_json(
                json.dumps(value)
            )
        return value

    def storage_document(self) -> dict[str, Any]:
        """Serialize only when the repository writes or returns audit item bytes."""
        value = self.model_dump(mode="python", by_alias=True, exclude_unset=True)
        value["body"] = self.model_dump(mode="json", by_alias=True, exclude_unset=True)[
            "body"
        ]
        if self._stored_body is not None:
            if json_sha256(value["body"]) != self._hydrated_body_sha256:
                raise IntegrityViolation(
                    "Hydrated audit body changed after immutable storage"
                )
            value["body"] = deepcopy(self._stored_body)
        return value


class UserMessageItem(ItemEnvelope):
    type: Literal["user_message"]
    body: UserMessageBody


class DocumentsItem(ItemEnvelope):
    type: Literal["documents"]
    body: DocumentsBody


class AttemptItem(ItemEnvelope):
    type: Literal["attempt"]
    body: AttemptBody


class DraftItem(ItemEnvelope):
    type: Literal["draft"]
    body: DraftBody


class StatusItem(ItemEnvelope):
    type: Literal["status"]
    body: StatusBody


class AcceptedItem(ItemEnvelope):
    type: Literal["accepted"]
    body: AcceptedBody


class ModelReviewItem(ItemEnvelope):
    type: Literal["model_review"]
    body: ModelReviewBody


class CQReviewItem(ItemEnvelope):
    type: Literal["cq_review"]
    body: CQReviewBody


class ArtifactReviewItem(ItemEnvelope):
    type: Literal["artifact_review"]
    body: ArtifactReviewBody


class ExtractionReviewItem(ItemEnvelope):
    type: Literal["extraction_review"]
    body: ExtractionReviewBody


class StageCheckpointItem(ItemEnvelope):
    type: Literal["stage_checkpoint"]
    body: StageCheckpointBody


class StageReviewItem(ItemEnvelope):
    type: Literal["stage_review"]
    body: StageReviewBody


class CQDecisionItem(ItemEnvelope):
    type: Literal["cq_decision"]
    body: CQDecisionBody


class CarryForwardItem(ItemEnvelope):
    type: Literal["carry_forward"]
    body: CarryForwardBody


class CompactionItem(ItemEnvelope):
    type: Literal["compaction"]
    body: CompactionBody


ThreadItemRecord = Annotated[
    UserMessageItem
    | DocumentsItem
    | AttemptItem
    | DraftItem
    | StatusItem
    | AcceptedItem
    | ModelReviewItem
    | CQReviewItem
    | ArtifactReviewItem
    | ExtractionReviewItem
    | StageCheckpointItem
    | StageReviewItem
    | CQDecisionItem
    | CarryForwardItem
    | CompactionItem,
    Field(discriminator="type"),
]
THREAD_ITEM: TypeAdapter[ThreadItemRecord] = TypeAdapter(ThreadItemRecord)


class ThreadRecord(ThreadScope):
    model_config = ConfigDict(frozen=True, strict=True, extra="allow")

    thread_id: ReferenceId = Field(alias="_id")
    task: Literal["annotation", "datamodel", "extraction"]
    branch: ReferenceId
    documents: tuple[DocumentRef, ...]
    status: Status
    lane: Literal["interactive", "batch"]
    batch_id: ReferenceId | None = None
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
    continuation_pending: CarryContext | None = None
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
            return tuple(declared_reference_fields(DocumentRef, item) for item in value)
        return value

    @field_validator("model_draft", mode="before")
    @classmethod
    def reference_model_draft(cls, value: Any) -> Any:
        return declared_reference_fields(ModellingDraftRef, value)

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
            self.work is None
            or self.work.token is None
            or self.current_attempt_id is None
        ):
            raise ValueError("running thread lacks its work claim")
        if (
            self.work is not None
            and self.work.attempt_item_id != self.current_attempt_id
        ):
            raise ValueError("stored work pointer differs from its current attempt")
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
        return (
            self.current_draft is not None
            and self.current_draft.item_id == item_id
            and self.current_draft.revision == revision
        )

    def storage_document(self) -> dict[str, Any]:
        """Repository write adapter only; consumers use typed attributes."""
        value = self.model_dump(mode="python", by_alias=True, exclude_unset=True)
        value["documents"] = [
            document.model_dump(mode="json") for document in self.documents
        ]
        value["initial_document_ids"] = list(self.initial_document_ids)
        if self.pending_item is not None:
            value["pending_item"] = self.pending_item.storage_document()
        if self.continuation_pending is not None:
            value["continuation_pending"] = self.continuation_pending.model_dump(
                mode="json", exclude_unset=True
            )
        return value


def stored_thread(value: dict[str, Any]) -> ThreadRecord:
    with stored_data_errors():
        if isinstance(value.get("continuation_pending"), dict):
            value = {
                **value,
                "continuation_pending": CarryContext.model_validate_json(
                    json.dumps(value["continuation_pending"])
                ),
            }
        return ThreadRecord.model_validate(value)


def stored_item(value: dict[str, Any]) -> ThreadItemRecord:
    with stored_data_errors():
        return THREAD_ITEM.validate_python(value)


def may_reselect_after_connection_failure(thread: ThreadRecord) -> bool:
    return (
        thread.status == "needs_input"
        and thread.current_draft is None
        and thread.work is not None
        and thread.work.last_error == "connection_unavailable"
    )
