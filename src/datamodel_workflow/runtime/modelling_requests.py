"""Unresolved user choices for one authorized modelling preparation."""

from datamodel_workflow.generation.context import (
    CompletionSelection,
    WorkflowContextChoice,
)
from datamodel_workflow.core.models import FrozenModel
from ..generation.limits import OutputChoice
from ..generation.modelling_inputs import SelectedCQs
from ..generation.prompts import PersonalPromptChoice
from ..threads.saved_artifacts import SavedArtifactSelector


class ModellingRequest(FrozenModel):
    document_ids: tuple[str, ...]
    intent: str
    branch: str
    selection: CompletionSelection
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    selected_cqs: SelectedCQs | None = None
    artifact_inputs: dict[str, SavedArtifactSelector] | None = None
    output_choice: OutputChoice | None = None
