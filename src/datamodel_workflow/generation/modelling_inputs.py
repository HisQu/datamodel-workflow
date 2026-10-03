from __future__ import annotations
from typing import Self
from pydantic import Field, model_validator
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.text_references import DocumentRef, TextSha256
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
)
from datamodel_workflow.datamodel.design.assessments import AssessedArtifact
from datamodel_workflow.datamodel.design.proposals import CQProposal, PlanProposal
from datamodel_workflow.datamodel.design.verification import VerificationArtifact

ArtifactProposal = (
    PlanProposal
    | TBoxProposal
    | ABoxProposal
    | SHACLProposal
    | VerificationArtifact
    | AssessedArtifact
)


class SelectedCQs(FrozenModel):
    """One saved decision's exact, unassessed questions selected for a new attempt."""

    thread_id: str = Field(min_length=1, max_length=120)
    decision_item_id: str = Field(min_length=1, max_length=120)
    result_sha256: TextSha256
    proposal: CQProposal
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def exact_result(self) -> Self:
        if json_sha256(self.proposal.model_dump(mode="json")) != self.result_sha256:
            raise ValueError("selected CQ result differs from its saved decision hash")
        if len(set(self.evidence_documents)) != len(self.evidence_documents):
            raise ValueError("selected CQ evidence documents must be distinct")
        return self
