"""Immutable references and pure thread lifecycle rules."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..errors import InvalidRequest
from ..projects.context import DatamodelSnapshotRef
from ..text_references import DocumentRef, ReferenceId, TextSha256

Status = Literal[
    "queued",
    "running",
    "needs_review",
    "needs_input",
    "failed",
    "accepted",
    "discarded",
    "cancelled",
]

_TRANSITIONS: dict[str, frozenset[str]] = {
    "queued": frozenset({"running", "cancelled"}),
    "running": frozenset(
        {"queued", "needs_review", "needs_input", "failed", "cancelled"}
    ),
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
        raise InvalidRequest(
            f"invalid thread transition: {current} -> {target}",
            code="thread.transition.invalid",
        )
    return target


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class ModellingDraftRef(FrozenModel):
    """An exact saved modelling result, independent of later thread revisions."""

    model_thread_id: str = Field(min_length=1, max_length=120)
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)


def declared_reference_fields(model: type[BaseModel], value: Any) -> Any:
    """Project raw references onto their declared fields before boundary validation."""
    if isinstance(value, Mapping):
        return {name: value[name] for name in model.model_fields if name in value}
    return value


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
    prompt: ArtifactRevision | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    mapping_recipe: ArtifactRevision | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    cqs: tuple[ArtifactRevision, ...] = ()
    shapes: tuple[ArtifactRevision, ...] = ()
    connection_id: ReferenceId | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    model_id: ReferenceId | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    context_identity_sha256: TextSha256 | None = None
    example_documents: tuple[DocumentRef, ...] = ()
    example_selection_reason: str | None = None


class HumanDraftEdit(FrozenModel):
    """A recorded human edit of an exact draft revision and its evidence."""

    parent_draft_item_id: ReferenceId
    parent_draft_revision: int = Field(strict=True, ge=1)
    parent_output_sha256: TextSha256
    editor_id: ReferenceId
    evidence_documents: tuple[DocumentRef, ...]


class HumanModelEdit(HumanDraftEdit):
    changed_fields: tuple[Literal["tbox", "abox", "shapes"], ...]


class HumanAnnotationEdit(HumanDraftEdit):
    """Annotation edit ancestry; entity changes remain in the versioned draft."""


class DraftMetadata(FrozenModel):
    attempt_id: ReferenceId
    revision: int = Field(strict=True, ge=1)
    annotation_links: tuple[ReferenceId, ...] = ()
    ontology_links: tuple[ReferenceId, ...] = ()
    human_model_edit: HumanModelEdit | None = None
    human_annotation_edit: HumanAnnotationEdit | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )


class Draft(DraftMetadata):
    """Write command; the repository validates its complete output before persistence."""

    content: dict[str, Any]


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
