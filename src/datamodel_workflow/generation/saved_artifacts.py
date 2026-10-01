"""Typed saved-stage values bound to a later modelling recipe."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation

from collections.abc import Iterable, Mapping
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, RootModel, model_validator

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.text_references import DocumentRef, TextSha256
from datamodel_workflow.generation.context import AnnotationDraft
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.result_kinds import SavedArtifactKind
from .stages.artifacts import ABoxProposal, SHACLProposal, TBoxProposal
from datamodel_workflow.core.artifacts import ArtifactKind, ArtifactRef, artifact_ref
from datamodel_workflow.generation.stages.assessments import AssessedArtifact
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from .stages.modelling import CQProposal, ModelProposal, PlanProposal
from .verification import VerificationArtifact


class SavedArtifactSelector(FrozenModel):
    """An exact saved producer selection, without storage or application dependencies."""

    thread_id: str = Field(min_length=1, max_length=120)
    item_id: str = Field(min_length=1, max_length=180)
    stage_id: str = Field(min_length=1, max_length=120)
    sha256: TextSha256


class SourceAnnotation(FrozenModel):
    """One annotation in the exact ordered collection consumed by later stages."""

    source_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,120}$")
    document: DocumentRef
    annotation: AnnotationDraft


class AnnotationCollection(RootModel[tuple[SourceAnnotation, ...]]):
    """Typed annotation collection with the existing JSON-array binding shape."""

    model_config = ConfigDict(frozen=True, strict=True)
    root: tuple[SourceAnnotation, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def distinct_sources(self) -> Self:
        if len({item.source_id for item in self.root}) != len(self.root) or len(
            {item.document for item in self.root}
        ) != len(self.root):
            raise ValueError("annotation collection sources must be distinct")
        return self


def annotation_collection(
    rows: Iterable[tuple[str, DocumentRef, AnnotationDraft]],
) -> AnnotationCollection:
    """Use one ordered annotation binding for accepted, generated and saved inputs."""
    return AnnotationCollection(
        tuple(
            SourceAnnotation(
                source_id=source_id,
                document=document,
                annotation=draft,
            )
            for source_id, document, draft in rows
        )
    )


_SAVED_KINDS = {"annotation": "annotations", "cq": "cqs"}


def saved_artifact_kind(proposal_kind: str) -> str:
    """Translate durable producer kinds into the recipe's semantic artifact kinds."""
    return _SAVED_KINDS.get(proposal_kind, proposal_kind)


def saved_proposal_kind(kind: str) -> str:
    """Return the durable kind expected when resolving one semantic saved input."""
    return next(
        (producer for producer, saved in _SAVED_KINDS.items() if saved == kind), kind
    )


SavedProposal = (
    CQProposal
    | PlanProposal
    | TBoxProposal
    | ABoxProposal
    | SHACLProposal
    | ModelProposal
    | VerificationArtifact
    | AssessedArtifact
    | AnnotationCollection
)

SAVED_PROPOSAL_TYPES: dict[SavedArtifactKind, type[SavedProposal]] = {
    "annotations": AnnotationCollection,
    "cqs": CQProposal,
    "plan": PlanProposal,
    "tbox": TBoxProposal,
    "abox": ABoxProposal,
    "shacl": SHACLProposal,
    "model": ModelProposal,
    "verification": VerificationArtifact,
    "assessment": AssessedArtifact,
}


class SelectedSavedArtifact(FrozenModel):
    """Frozen proposal, original event and all source evidence for an alias."""

    alias: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    kind: SavedArtifactKind
    origin: SavedArtifactOrigin
    proposal: SavedProposal
    evidence_documents: tuple[DocumentRef, ...] = ()

    @model_validator(mode="after")
    def exact_proposal(self) -> Self:
        if not isinstance(self.proposal, SAVED_PROPOSAL_TYPES[self.kind]):
            raise ValueError("selected saved artifact differs from its declared kind")
        if json_sha256(self.proposal.model_dump(mode="json")) != self.origin.sha256:
            raise ValueError(
                "selected saved artifact differs from its original content hash"
            )
        if len(set(self.evidence_documents)) != len(self.evidence_documents):
            raise ValueError("selected saved artifact evidence must be distinct")
        return self


def external_producer(alias: str) -> str:
    return f"external.{alias}"


def selected_saved_artifact(
    selected_artifacts: Iterable[SelectedSavedArtifact],
    producer_id: str,
) -> SelectedSavedArtifact:
    """Find the exact frozen alias selected by a recipe's external producer."""
    selected = next(
        (
            item
            for item in selected_artifacts
            if external_producer(item.alias) == producer_id
        ),
        None,
    )
    if selected is None:
        raise IntegrityViolation(
            "external artifact binding lacks its frozen typed selection"
        )
    return selected


def bound_proposal(
    selected_artifacts: Iterable[SelectedSavedArtifact],
    producer_id: str,
    artifacts: Mapping[str, object],
) -> object | None:
    """Resolve a recipe binding through the same owner in execution and review."""
    if not producer_id.startswith("external."):
        return artifacts.get(producer_id)
    return selected_saved_artifact(selected_artifacts, producer_id).proposal


def bound_artifact_ref(
    selected_artifacts: Iterable[SelectedSavedArtifact],
    producer_id: str,
    kind: ArtifactKind,
    payload: BaseModel | object,
) -> ArtifactRef:
    """Reference an external artifact by its original producer, never its alias."""
    if not producer_id.startswith("external."):
        return artifact_ref(producer_id, kind, payload)
    selected = selected_saved_artifact(selected_artifacts, producer_id)
    if selected.kind != kind:
        raise IntegrityViolation(
            "external artifact binding lacks its frozen typed selection"
        )
    return artifact_ref(selected.origin.stage_id, kind, payload, origin=selected.origin)


def matches_verification_input(
    checked: ArtifactRef,
    target: ArtifactRef,
    verification: ArtifactRef,
) -> bool:
    """Resolve old local report references within the report's original attempt."""
    if checked.origin is not None or verification.origin is None:
        return checked == target
    return (
        target.origin is not None
        and (checked.producer_id, checked.kind, checked.sha256)
        == (target.producer_id, target.kind, target.sha256)
        and (target.origin.thread_id, target.origin.attempt_id)
        == (verification.origin.thread_id, verification.origin.attempt_id)
    )
