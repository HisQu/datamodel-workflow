"""Immutable references and pure thread lifecycle rules."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..projects.context import DatamodelSnapshotRef
from ..text_references import DocumentRef, ReferenceId, TextSha256

Status = Literal[
    "queued", "running", "needs_review", "needs_input", "failed",
    "accepted", "discarded", "cancelled",
]

_TRANSITIONS: dict[str, frozenset[str]] = {
    "queued": frozenset({"running", "cancelled"}),
    "running": frozenset({"queued", "needs_review", "needs_input", "failed", "cancelled"}),
    "needs_review": frozenset({"queued", "needs_input", "discarded", "cancelled"}),
    "needs_input": frozenset({"queued", "discarded", "cancelled"}),
    "failed": frozenset({"queued", "discarded", "cancelled"}),
    "accepted": frozenset(),
    "discarded": frozenset(),
    "cancelled": frozenset(),
}


def transition_status(current: Status, target: Status) -> Status:
    """The single lifecycle rule; acceptance has its own guarded command."""
    if target not in _TRANSITIONS[current]:
        raise ValueError(f"invalid thread transition: {current} -> {target}")
    return target


def may_reselect_after_connection_failure(thread: Mapping[str, Any]) -> bool:
    """A credential failure before any draft permits a newly prepared attempt."""
    work = thread.get("work")
    return (
        thread.get("status") == "needs_input"
        and thread.get("current_draft") is None
        and isinstance(work, Mapping)
        and work.get("last_error") == "connection_unavailable"
    )


def accepted_annotation_projection(record: dict[str, Any] | None) -> dict[str, Any] | None:
    """Expose reviewed annotation data without an owner's private generation turns."""
    if record is None:
        return None
    content = record.get("content")
    fields = ("draft", "report", "section_spans")
    public_content = (
        {key: deepcopy(content[key]) for key in fields if key in content}
        if isinstance(content, dict) else {}
    )
    return {**record, "content": public_content}


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class ModellingDraftRef(FrozenModel):
    """An exact saved modelling result, independent of later thread revisions."""

    model_thread_id: str = Field(min_length=1, max_length=120)
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)


class ArtifactRevision(FrozenModel):
    artifact_id: ReferenceId
    revision: ReferenceId


class ThreadScope(FrozenModel):
    project_id: ReferenceId
    owner_id: ReferenceId


class ThreadCreate(ThreadScope):
    thread_id: ReferenceId
    task: ReferenceId
    branch: ReferenceId
    documents: tuple[DocumentRef, ...] = ()
    initial_message: str = Field(min_length=1)
    lane: Literal["interactive", "batch"] = "interactive"
    initial_status: Literal["queued", "needs_input"] = "queued"
    model_draft: ModellingDraftRef | None = None

    @model_validator(mode="after")
    def documents_match_project(self) -> ThreadCreate:
        if self.model_draft is not None and self.task != "extraction":
            raise ValueError("only extraction threads can bind a modelling draft")
        if self.task != "datamodel" and not self.documents:
            raise ValueError("annotation thread requires a linked document")
        if any(doc.project_id != self.project_id for doc in self.documents):
            raise ValueError("all documents must belong to the thread project")
        if len(set(self.documents)) != len(self.documents):
            raise ValueError("duplicate document reference")
        if not self.initial_message.strip():
            raise ValueError("initial message must contain text")
        return self


class Attempt(FrozenModel):
    attempt_id: ReferenceId
    intent_item_ids: tuple[ReferenceId, ...] = Field(min_length=1)
    documents: tuple[DocumentRef, ...] = Field(min_length=1)
    snapshot: DatamodelSnapshotRef
    prompt: ArtifactRevision
    cqs: tuple[ArtifactRevision, ...] = ()
    shapes: tuple[ArtifactRevision, ...] = ()
    connection_id: ReferenceId
    model_id: ReferenceId
    context_identity_sha256: TextSha256 | None = None
    example_documents: tuple[DocumentRef, ...] = ()
    example_selection_reason: str | None = None


class Draft(FrozenModel):
    attempt_id: ReferenceId
    revision: int = Field(strict=True, ge=1)
    content: dict[str, Any]
    annotation_links: tuple[ReferenceId, ...] = ()
    ontology_links: tuple[ReferenceId, ...] = ()


class AcceptedScope(FrozenModel):
    project_id: ReferenceId
    branch: ReferenceId
    task: ReferenceId
    snapshot_sha256: TextSha256
    document: DocumentRef

    @model_validator(mode="after")
    def project_matches_document(self) -> AcceptedScope:
        if self.document.project_id != self.project_id:
            raise ValueError("accepted scope document belongs to another project")
        return self


class AcceptCommand(ThreadScope):
    operation_id: ReferenceId
    thread_id: ReferenceId
    draft_item_id: ReferenceId
    draft_revision: int = Field(strict=True, ge=1)
    expected_accepted_revision: int = Field(strict=True, ge=0)
    document: DocumentRef
