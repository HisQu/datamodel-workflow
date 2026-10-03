"""Owner-scoped commands for an extraction draft pilot and its review receipt."""

from __future__ import annotations


from typing import Literal


from pydantic import Field, model_validator


from ..generation.context import CompletionSelection

from datamodel_workflow.core.limits import OutputChoice

from datamodel_workflow.core.text_references import ReferenceId, TextSha256


from datamodel_workflow.threads.models import ModellingDraftRef


from datamodel_workflow.datamodel.validation.review import ReviewedCQ


from .thread_contracts import RevisionRequest


class RunExtraction(RevisionRequest):
    document_id: ReferenceId
    intent_item_id: ReferenceId
    candidate_sha256: TextSha256
    selection: CompletionSelection | None = None
    output_choice: OutputChoice | None = None
    model_draft: ModellingDraftRef | None = None
    publication_operation_id: ReferenceId | None = None
    release_sha256: TextSha256 | None = None

    @model_validator(mode="after")
    def one_authority(self) -> RunExtraction:
        if (
            sum(
                value is not None
                for value in (
                    self.model_draft,
                    self.publication_operation_id,
                    self.release_sha256,
                )
            )
            > 1
        ):
            raise ValueError(
                "Select one saved draft, published pilot, or reviewed release"
            )
        return self


class ReviewExtraction(RevisionRequest):
    draft_item_id: ReferenceId
    draft_revision: int = Field(strict=True, ge=1)
    decision: Literal["reviewed", "changes_requested"]
    current_sample_cqs: list[ReviewedCQ] | None = None


class RegisterPilot(RevisionRequest):
    pilot_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    candidate_sha256: TextSha256
    model_draft: ModellingDraftRef | None = None
    publication_operation_id: ReferenceId | None = None
