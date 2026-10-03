from __future__ import annotations
from ..core.models import FrozenModel
from collections.abc import Mapping
from typing import Any, Literal
from pydantic import BaseModel, Field
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256

Status = Literal[
    "queued",
    "running",
    "needs_review",
    "needs_input",
    "failed",
    "accepted",
    "completed",
    "rejected",
    "discarded",
    "cancelled",
]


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
