"""One validated engine envelope; workflow policies may choose narrower limits."""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field


FeedbackLimit = Annotated[int, Field(strict=True, ge=0, le=8)]
WorkflowFeedbackLimit = Annotated[FeedbackLimit, Field(le=3)]
PositiveTokenCount = Annotated[int, Field(strict=True, ge=1)]
ToolRounds = Annotated[int, Field(strict=True, ge=1, le=8)]
ToolCalls = Annotated[int, Field(strict=True, ge=1, le=32)]
StageProviderCalls = Annotated[int, Field(strict=True, ge=1, le=32)]
TotalProviderCalls = Annotated[int, Field(strict=True, ge=1, le=128)]
TotalEstimatedTokens = Annotated[int, Field(strict=True, ge=1, le=10_000_000)]
# Installation modelling policy is deliberately narrower than the engine envelope.
ModellingEstimatedTokens = Annotated[TotalEstimatedTokens, Field(le=2_000_000)]
DeadlineSeconds = Annotated[float, Field(strict=True, gt=0, le=86_400, allow_inf_nan=False)]


DEFAULT_MAX_OUTPUT_TOKENS = 4096
DEFAULT_REQUEST_TOKEN_BUDGET = 32_000
MAX_ACCEPTED_EXAMPLES = 20


class RunLimits(BaseModel):
    """Immutable chosen values shared by provider execution and usage counters."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    feedback_limit: FeedbackLimit = 1
    max_output_tokens: PositiveTokenCount | None = DEFAULT_MAX_OUTPUT_TOKENS
    request_token_budget: PositiveTokenCount | None = DEFAULT_REQUEST_TOKEN_BUDGET
    max_tool_rounds: ToolRounds = 4
    max_tool_calls: ToolCalls = 12
    max_provider_calls_per_stage: StageProviderCalls = 12
    max_total_provider_calls: TotalProviderCalls = 16
    max_total_estimated_tokens: TotalEstimatedTokens = 120_000
    deadline_seconds: DeadlineSeconds | None = None

    @classmethod
    def from_model(cls, value: BaseModel) -> Self:
        """Read flat frozen fields without changing their persisted representation."""
        return cls.model_validate({
            name: getattr(value, name)
            for name in cls.model_fields if hasattr(value, name)
        })


DEFAULT_RUN_LIMITS = RunLimits()
