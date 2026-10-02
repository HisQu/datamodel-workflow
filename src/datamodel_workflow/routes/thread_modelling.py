"""Small modelling commands using the same authorization, queue and audit history."""

from __future__ import annotations


from typing import Literal


from pydantic import Field, field_validator


from ..generation.context import CompletionSelection, WorkflowContextChoice

from datamodel_workflow.core.limits import OutputChoice


from ..generation.prompts import PersonalPromptChoice


from datamodel_workflow.core.text_references import ReferenceId


from ..generation.saved_artifacts import SavedArtifactSelector


from .thread_contracts import RevisionRequest


class RunModel(RevisionRequest):
    selection: CompletionSelection
    output_choice: OutputChoice | None = None
    document_ids: list[ReferenceId] = Field(min_length=1, max_length=20)
    intent_item_id: str = Field(min_length=1, max_length=120)
    prior_draft_item_id: str | None = Field(default=None, min_length=1, max_length=120)
    cq_decision_item_id: str | None = Field(default=None, min_length=1, max_length=120)
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    artifact_inputs: dict[str, SavedArtifactSelector] = Field(default_factory=dict)
    expected_prepared_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )

    @field_validator("document_ids")
    @classmethod
    def unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate selected document ID")
        return value


class ReviewModel(RevisionRequest):
    draft_item_id: str = Field(min_length=1, max_length=120)
    draft_revision: int = Field(strict=True, ge=1)
    decision: Literal["reviewed", "changes_requested"]
