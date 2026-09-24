"""Nonsecret configuration for installed workflow capabilities."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..datamodel_snapshots.resolver import SourceRequest
from ..knowledge.config import KnowledgeConfig
from ..projects.config import SourcePath, StableId
from .queue import WorkerPolicy


class ModellingConfig(BaseModel):
    """Explicit Mode A target and independently pinned modelling prompt."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_module_id: StableId
    target_shapes_path: SourcePath | None = None
    prompt_source: SourceRequest
    interpretation_allowed: bool = False
    # Current accepted projection contains reviewed annotations, not approved model bundles.
    example_task: Literal["annotation"] | None = None
    max_total_provider_calls: int = Field(default=16, ge=1, le=128)
    max_total_estimated_tokens: int = Field(default=120000, ge=1, le=2000000)


class WorkflowConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    prompt_source: SourceRequest | None = None
    prompt_write_branch: str | None = Field(default=None, min_length=1)
    worker: WorkerPolicy = Field(default_factory=WorkerPolicy)
    max_source_characters: int = Field(default=100000, ge=1, le=1000000)
    max_output_tokens: int = Field(default=4096, ge=1, le=32000)
    feedback_limit: int = Field(default=1, ge=0, le=3)
    context_token_budget: int = Field(default=12000, ge=256, le=128000)
    request_token_budget: int = Field(default=32768, ge=1024, le=262144)
    index_path: str | None = None
    index_revision: str | None = None
    knowledge: KnowledgeConfig | None = None
    modelling: ModellingConfig | None = None
    publication_repository: str | None = Field(
        default=None, pattern=r"^HisQu/[A-Za-z0-9_][A-Za-z0-9_.-]*$",
    )
    max_examples: int = Field(default=5, ge=1, le=20)
    example_candidate_limit: int = Field(default=1000, ge=1, le=10000)
