from __future__ import annotations
from typing import Self
from pydantic import ConfigDict, Field, RootModel, model_validator
from datamodel_workflow.core.text_references import DocumentRef, TextSha256
from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
)
from datamodel_workflow.datamodel.design.assessments import AssessedArtifact
from datamodel_workflow.datamodel.design.proposals import (
    CQProposal,
    ModelProposal,
    PlanProposal,
)
from datamodel_workflow.datamodel.design.verification import VerificationArtifact


class SavedArtifactSelector(FrozenModel):
    """An exact saved producer selection, without storage or application dependencies."""

    thread_id: str = Field(min_length=1, max_length=120)
    item_id: str = Field(min_length=1, max_length=180)
    stage_id: str = Field(min_length=1, max_length=120)
    sha256: TextSha256


class SourceAnnotation(FrozenModel):
    """One annotation in the exact ordered collection consumed by later stages."""

    source_id: str = Field(pattern="^[a-zA-Z0-9_.-]{1,120}$")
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
