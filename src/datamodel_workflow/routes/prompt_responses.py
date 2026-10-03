"""Public recipe reads, writes, starters and installed stage contracts."""

from typing import Literal

from pydantic import BaseModel

from datamodel_workflow.corpus.applicability import RecipeApplicability
from ..generation.prompts import PromptMessage, PromptSource
from ..pipeline.models import Recipe


class PromptView(BaseModel):
    source: PromptSource
    content: str
    prompt_set: Recipe
    can_write: bool
    write_reason: str | None


class PersonalPromptView(PromptView):
    blob_sha: str | None
    last_changed_at: str | None
    can_create_copy: Literal[True]


class StageExternalSource(BaseModel):
    id: str
    label: str


class StageInput(BaseModel):
    name: str
    accepts: str
    required: bool
    saved_artifact: Literal[True] | None = None
    external_sources: list[StageExternalSource] | None = None


class StageType(BaseModel):
    type: str
    output: str
    execution_mode: Literal["deterministic", "provider", "human"]
    starter_feedback: list[PromptMessage] | None = None
    starter_finish: list[PromptMessage] | None = None
    tools: list[str]
    starter_messages: list[PromptMessage] | None = None
    inputs: list[StageInput]


class StageTypePage(BaseModel):
    items: list[StageType]


class StarterComponent(BaseModel):
    role: Literal["recipe"]
    source: PromptSource
    prompt_sha256: str
    last_changed_at: str | None


class PromptStarter(BaseModel):
    id: str
    recipe_id: str
    name: str
    source: PromptSource
    result_types: tuple[str, ...]
    display_name: str
    description: str
    last_changed_at: str | None
    modified_status: Literal["verified", "unknown"]
    components: list[StarterComponent]
    prompt_set: Recipe


class OmittedStarter(BaseModel):
    id: str
    reason: str


class PromptStarterPage(BaseModel):
    items: list[PromptStarter]
    omitted: list[OmittedStarter]


class PersonalPromptSummary(BaseModel):
    set_id: str
    source: PromptSource
    prompt_sha256: str
    blob_sha: str
    applicability: RecipeApplicability | None = None


class PersonalPromptPageView(BaseModel):
    items: list[PersonalPromptSummary]
    next_cursor: str | None


class PromptSaveResult(BaseModel):
    set_id: str
    path: str
    saved: Literal[True]
    source: PromptSource
    blob_sha: str


class PromptPreviewResult(BaseModel):
    task: Literal["annotation", "datamodel"]
    prompt_sha256: str
    prompt_set: Recipe
