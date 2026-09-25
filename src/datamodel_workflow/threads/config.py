"""Nonsecret configuration for installed workflow capabilities."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..datamodel_snapshots.models import SourceRequest
from ..extraction.prepared import ExtractionLimits
from ..knowledge.config import KnowledgeConfig
from ..projects.context import SourcePath, StableId
from ..validation.models import ValidationPolicy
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


class ExtractionConfig(ExtractionLimits):
    """Pinned prompt and one-record draft pilot budget; no release authority."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prompt_source: SourceRequest
    policy: ValidationPolicy = Field(default_factory=lambda: ValidationPolicy(
        scope="document", require_shapes=True, require_reviewed=False,
    ))

    @model_validator(mode="after")
    def draft_contract(self) -> ExtractionConfig:
        if (self.policy.scope != "document" or not self.policy.require_shapes
                or self.policy.require_reviewed):
            raise ValueError("extraction pilot needs document scope and required shapes without release review")
        if (not math.isfinite(self.policy.max_seconds) or self.policy.max_seconds <= 0
                or self.policy.max_triples <= 0):
            raise ValueError("extraction checker needs positive finite seconds and triple limit")
        return self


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
    extraction: ExtractionConfig | None = None
    publication_repository: str | None = Field(
        default=None, pattern=r"^HisQu/[A-Za-z0-9_][A-Za-z0-9_.-]*$",
    )
    max_examples: int = Field(default=5, ge=1, le=20)
    example_candidate_limit: int = Field(default=1000, ge=1, le=10000)

    @model_validator(mode="after")
    def extraction_fits_worker(self) -> WorkflowConfig:
        if (self.extraction is not None
                and self.extraction.deadline_seconds > self.worker.run_timeout_seconds):
            raise ValueError("extraction provider deadline exceeds the worker run timeout")
        return self
