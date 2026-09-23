"""Nonsecret configuration for the installed annotation capability."""

from pydantic import BaseModel, ConfigDict, Field

from ..datamodel_snapshots.resolver import SourceRequest
from ..knowledge.config import KnowledgeConfig
from .queue import WorkerPolicy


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
    max_examples: int = Field(default=5, ge=1, le=20)
    example_candidate_limit: int = Field(default=1000, ge=1, le=10000)
