"""One explicit frozen payload contract for every installed audit item kind."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import ConfigDict, Field, field_validator, model_validator

from datamodel_workflow.core.models import FrozenModel
from ..generation.modelling_checkpoint import ModellingCheckpoint
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256
from ..validation.review import ReviewedCQ
from .context_models import (
    CarryContext,
    CQDecisionLink,
    CQQuestionCollection,
    CQResolvedSource,
)
from .cq.contracts import CQDecisionRequest
from .item_outputs import DraftContent
from datamodel_workflow.core.scopes import AcceptedScope
from datamodel_workflow.threads.models import Attempt, DraftMetadata, Status
from .preparation_storage import StoredPreparedWork

StageCheckpointBody = ModellingCheckpoint


class UserMessageBody(FrozenModel):
    text: str = Field(min_length=1)

    @field_validator("text")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("stored user message must contain text")
        return value


class DocumentsBody(FrozenModel):
    documents: tuple[DocumentRef, ...]


class AttemptBody(Attempt):
    prepared: StoredPreparedWork | None = None
    kind: Literal["annotation", "datamodel", "extraction"] = "annotation"
    input_sha256: TextSha256 | None = None
    prompt_sha256: TextSha256 | None = None
    candidate_sha256: TextSha256 | None = None
    source_document: DocumentRef | None = None

    @model_validator(mode="after")
    def exact_preparation_identity(self) -> Self:
        prepared = self.prepared
        if prepared is not None:
            if self.kind != prepared.kind or self.input_sha256 != prepared.input_sha256:
                raise ValueError("attempt metadata differs from its frozen preparation")
            if prepared.kind == "extraction":
                if (
                    self.candidate_sha256 != prepared.candidate.candidate_sha256
                    or self.source_document != prepared.source.document
                ):
                    raise ValueError(
                        "extraction metadata differs from its frozen preparation"
                    )
            elif self.prompt_sha256 != prepared.prompt_sha256:
                raise ValueError("prompt metadata differs from its frozen preparation")
        return self


class DraftBody(DraftMetadata):
    content: DraftContent


class StatusBody(FrozenModel):
    from_status: Status = Field(alias="from")
    to: Status
    reason: str | None = None
    attempt_token: ReferenceId | None = None


class AcceptedBody(FrozenModel):
    operation_id: ReferenceId
    scope: AcceptedScope
    accepted_revision: int = Field(ge=1)
    draft_item_id: ReferenceId


class ModelReviewBody(FrozenModel):
    draft_item_id: ReferenceId
    draft_revision: int = Field(ge=1)
    decision: Literal["reviewed", "changes_requested"]
    input_sha256: TextSha256
    prompt_sha256: TextSha256
    reviewer_id: ReferenceId
    output_sha256: TextSha256


class CQReviewBody(ModelReviewBody):
    cq_stage_id: ReferenceId | None = None
    cq_sha256: TextSha256 | None = None


class ArtifactReviewBody(ModelReviewBody):
    artifact_kind: Literal[
        "plan", "tbox", "abox", "shacl", "verification", "assessment"
    ]
    artifact_stage_id: ReferenceId | None = None
    proposal_sha256: TextSha256 | None = None


class ReviewedCQAnswer(ReviewedCQ):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ExtractionReviewBody(FrozenModel):
    draft_item_id: ReferenceId
    draft_revision: int = Field(ge=1)
    decision: Literal["reviewed", "changes_requested"]
    candidate_sha256: TextSha256
    run_input_sha256: TextSha256
    reviewer_id: ReferenceId
    authority: Literal["draft"]
    release_authorized: Literal[False]
    current_sample_cqs: tuple[ReviewedCQAnswer, ...] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    assessment_sha256: TextSha256 | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class StageReviewRequest(FrozenModel):
    expected_revision: int = Field(ge=1)
    attempt_id: ReferenceId
    stage_id: ReferenceId
    checkpoint_item_id: ReferenceId
    checkpoint_sha256: TextSha256
    decision: Literal["continue", "changes_requested"]
    reason: str | None


class StageReviewBody(FrozenModel):
    request: StageReviewRequest
    reviewer_id: ReferenceId


class CQDecisionBody(FrozenModel):
    request: CQDecisionRequest
    sources: tuple[CQResolvedSource, ...] = Field(min_length=1)
    result: CQQuestionCollection
    result_sha256: TextSha256
    links: tuple[CQDecisionLink, ...]
    actor_id: ReferenceId


class CarryForwardBody(FrozenModel):
    source_thread_id: ReferenceId
    source_revision: int = Field(ge=1)
    context: CarryContext


class CompactionBody(FrozenModel):
    context: CarryContext
    through_sequence: int = Field(ge=1)
