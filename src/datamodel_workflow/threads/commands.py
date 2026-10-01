"""Commands shared by thread orchestration and its transport callers."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..generation.context import CompletionSelection, WorkflowContextChoice
from ..generation.limits import OutputChoice
from ..generation.prompts import PersonalPromptChoice


class StartAnnotation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thread_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    document_id: str = Field(min_length=1, max_length=120)
    branch: str = Field(default="main", min_length=1, max_length=120)
    intent: str = Field(min_length=1, max_length=16000)
    selection: CompletionSelection
    output_choice: OutputChoice | None = None
    personal_prompt: PersonalPromptChoice | None = None
    context_choice: WorkflowContextChoice | None = None
    lane: Literal["interactive", "batch"] = "interactive"
