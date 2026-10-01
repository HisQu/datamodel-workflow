"""Explicit saved inputs selected separately for each cohort member."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.generation.context import (
    CompletionSelection,
    WorkflowContextChoice,
)
from ..generation.limits import OutputChoice
from ..generation.prompts import PersonalPromptChoice
from datamodel_workflow.core.text_references import ReferenceId, TextSha256
from .models import ModellingDraftRef
from ..generation.saved_artifacts import SavedArtifactSelector
from .cq.contracts import ThreadDecisionCQSource


class BatchMemberInputs(FrozenModel):
    artifact_inputs: dict[str, SavedArtifactSelector] = Field(default_factory=dict)
    cq_decision: ThreadDecisionCQSource | None = None


BatchTask = Literal["annotation", "datamodel", "extraction"]


class BatchPreparationRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    branch: str = Field(default="main", min_length=1, max_length=120)
    task: BatchTask = "annotation"
    document_ids: list[str] = Field(min_length=1)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection | None = None
    output_choice: OutputChoice | None = None
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    model_draft: ModellingDraftRef | None = None
    candidate_sha256: TextSha256 | None = None
    release_sha256: TextSha256 | None = None
    member_inputs: dict[ReferenceId, BatchMemberInputs] = Field(default_factory=dict)


class BatchStartRequest(BatchPreparationRequest):
    batch_id: str = Field(min_length=1, max_length=105, pattern=r"^[a-zA-Z0-9_-]+$")
    expected_prepared_sha256: TextSha256 | None = None
