"""Extraction policy without execution, provider or storage dependencies."""

from __future__ import annotations

import math
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from datamodel_workflow.datamodel.snapshots.models import SourceRequest
from datamodel_workflow.core.limits import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_REQUEST_TOKEN_BUDGET,
    DeadlineSeconds,
    FeedbackLimit,
    PositiveTokenCount,
    RunLimits,
    TotalEstimatedTokens,
    TotalProviderCalls,
)
from datamodel_workflow.datamodel.validation.models import ValidationPolicy


class ExtractionLimits(BaseModel):
    """Caller-owned limits frozen with each extraction attempt."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    max_source_characters: int = Field(default=100_000, ge=1)
    max_intent_characters: int = Field(default=16_000, ge=1)
    feedback_limit: FeedbackLimit = 0
    max_output_tokens: PositiveTokenCount | None = DEFAULT_MAX_OUTPUT_TOKENS
    estimated_output_tokens: PositiveTokenCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    request_token_budget: PositiveTokenCount = DEFAULT_REQUEST_TOKEN_BUDGET
    max_total_provider_calls: TotalProviderCalls = 1
    max_total_estimated_tokens: TotalEstimatedTokens = 32_000
    deadline_seconds: DeadlineSeconds = 120.0

    @property
    def run_limits(self) -> RunLimits:
        return RunLimits.from_model(self)

    @model_validator(mode="after")
    def feedback_fits_call_budget(self) -> Self:
        if self.feedback_limit + 1 > self.max_total_provider_calls:
            raise ValueError("extraction feedback exceeds the provider call budget")
        return self


class ExtractionConfig(ExtractionLimits):
    """Pinned prompt and one-record draft checking policy; no release authority."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=False)

    estimated_output_tokens: PositiveTokenCount | None = DEFAULT_MAX_OUTPUT_TOKENS
    prompt_source: SourceRequest | None = None
    acceptance_policy_source: SourceRequest | None = None
    provenance_mapping_source: SourceRequest | None = None
    mapping_recipe_source: SourceRequest | None = None
    policy: ValidationPolicy = Field(
        default_factory=lambda: ValidationPolicy(
            scope="document",
            require_shapes=True,
            require_reviewed=False,
        )
    )

    @model_validator(mode="after")
    def draft_contract(self) -> Self:
        if (self.prompt_source is None) == (self.mapping_recipe_source is None):
            raise ValueError(
                "Configure exactly one extraction prompt or deterministic mapping recipe"
            )
        if (
            self.policy.scope != "document"
            or not self.policy.require_shapes
            or self.policy.require_reviewed
        ):
            raise ValueError(
                "extraction pilot needs document scope and required shapes without release review"
            )
        if (
            not math.isfinite(self.policy.max_seconds)
            or self.policy.max_seconds <= 0
            or self.policy.max_triples <= 0
        ):
            raise ValueError(
                "extraction checker needs positive finite seconds and triple limit"
            )
        return self
