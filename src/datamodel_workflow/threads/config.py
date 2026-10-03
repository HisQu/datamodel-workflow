"""Nonsecret configuration for installed workflow capabilities."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from ..generation.prompts import configured_default_prompt_source
from ..corpus.config import CorpusSearchPolicy
from datamodel_workflow.datamodel.snapshots.models import SourceRequest
from ..extraction.config import ExtractionConfig
from datamodel_workflow.core.limits import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_RUN_LIMITS,
    MAX_ACCEPTED_EXAMPLES,
    ModellingEstimatedTokens,
    PositiveTokenCount,
    TotalProviderCalls,
    WorkflowFeedbackLimit,
)
from ..knowledge.config import KnowledgeConfig
from datamodel_workflow.core.context import SourcePath, StableId
from datamodel_workflow.core.models import FrozenModel


DefaultPromptSource = Annotated[
    SourceRequest, AfterValidator(configured_default_prompt_source)
]


class WorkerPolicy(FrozenModel):
    concurrency: int = Field(default=4, ge=1, le=32)
    interactive_burst: int = Field(default=4, ge=1, le=100)
    poll_seconds: float = Field(default=0.5, gt=0, le=30)
    run_timeout_seconds: float = Field(default=300.0, gt=0, le=3600)
    rate_limit_delay_seconds: float = Field(default=30.0, gt=0, le=3600)
    rate_limit_deadline_seconds: float = Field(default=600.0, gt=0, le=86400)
    max_rate_limit_deferrals: int = Field(default=3, ge=0, le=20)


class ModellingConfig(BaseModel):
    """Explicit Mode A target and independently pinned modelling prompt."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_module_id: StableId
    target_shapes_path: SourcePath | None = None
    target_cqs_path: SourcePath | None = None
    prompt_source: DefaultPromptSource
    interpretation_allowed: bool = False
    corpus_search: CorpusSearchPolicy | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    # Current accepted projection contains reviewed annotations, not approved model bundles.
    example_task: Literal["annotation"] | None = None
    max_total_provider_calls: TotalProviderCalls = (
        DEFAULT_RUN_LIMITS.max_total_provider_calls
    )
    max_total_estimated_tokens: ModellingEstimatedTokens = (
        DEFAULT_RUN_LIMITS.max_total_estimated_tokens
    )


class WorkflowConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    prompt_source: DefaultPromptSource | None = None
    prompt_write_branch: str | None = Field(default=None, min_length=1)
    worker: WorkerPolicy = Field(default_factory=WorkerPolicy)
    max_batch_documents: int = Field(default=20, ge=1, le=200)
    max_source_characters: int = Field(default=100000, ge=1, le=1000000)
    max_output_tokens: PositiveTokenCount | None = Field(
        default=DEFAULT_MAX_OUTPUT_TOKENS, le=32000
    )
    estimated_output_tokens: PositiveTokenCount = DEFAULT_MAX_OUTPUT_TOKENS
    feedback_limit: WorkflowFeedbackLimit = DEFAULT_RUN_LIMITS.feedback_limit
    context_token_budget: int = Field(default=12000, ge=256, le=128000)
    request_token_budget: PositiveTokenCount = Field(default=32768, ge=1024, le=262144)
    index_path: str | None = None
    index_revision: str | None = None
    knowledge: KnowledgeConfig | None = None
    modelling: ModellingConfig | None = None
    extraction: ExtractionConfig | None = None
    publication_repository: str | None = Field(
        default=None,
        pattern=r"^HisQu/[A-Za-z0-9_][A-Za-z0-9_.-]*$",
    )
    result_sharing_enabled: bool = False
    max_examples: int = Field(default=5, ge=1, le=MAX_ACCEPTED_EXAMPLES)
    example_candidate_limit: int = Field(default=1000, ge=1, le=10000)

    @property
    def recipe_sources(self) -> tuple[SourceRequest, ...]:
        """Every actual configured recipe source, in installed selection order."""
        return tuple(
            dict.fromkeys(
                source
                for source in (
                    self.prompt_source,
                    self.modelling.prompt_source if self.modelling else None,
                    self.extraction.prompt_source if self.extraction else None,
                    self.extraction.mapping_recipe_source if self.extraction else None,
                )
                if source is not None
            )
        )

    @model_validator(mode="after")
    def extraction_fits_worker(self) -> WorkflowConfig:
        if (
            self.extraction is not None
            and self.extraction.deadline_seconds > self.worker.run_timeout_seconds
        ):
            raise ValueError(
                "extraction provider deadline exceeds the worker run timeout"
            )
        return self
