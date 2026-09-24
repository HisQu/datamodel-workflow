"""Validate and serialize the frozen inputs for an extraction preview."""

from __future__ import annotations

import math
from typing import Literal, Self

from pydantic import Field, model_validator

from ..generation.context import CompletionSelection, FrozenModel
from ..generation.stages.modelling import SourceDocument
from .candidate import ExtractionCandidate, verify_candidate


class PreparedExtractionRun(FrozenModel):
    kind: Literal["extraction"] = "extraction"
    candidate: ExtractionCandidate
    source: SourceDocument
    intent: str = Field(min_length=1, max_length=16_000)
    selection: CompletionSelection
    feedback_limit: int = 0
    max_output_tokens: int = 4096
    request_token_budget: int = 32_000
    max_total_provider_calls: int = 1
    max_total_estimated_tokens: int = 32_000
    deadline_seconds: float = 120.0

    @model_validator(mode="after")
    def bounded_frozen_inputs(self) -> Self:
        validate_extraction_limits(
            source_text=self.source.text, intent=self.intent,
            feedback_limit=self.feedback_limit,
            max_output_tokens=self.max_output_tokens,
            request_token_budget=self.request_token_budget,
            max_total_provider_calls=self.max_total_provider_calls,
            max_total_estimated_tokens=self.max_total_estimated_tokens,
            deadline_seconds=self.deadline_seconds,
        )
        verify_candidate(self.candidate)
        return self


def validate_extraction_limits(
    *, source_text: str, intent: str, feedback_limit: int,
    max_output_tokens: int, request_token_budget: int,
    max_total_provider_calls: int, max_total_estimated_tokens: int,
    deadline_seconds: float,
) -> None:
    """One pure bound for direct previews and persisted worker runs."""
    if (
        not intent.strip() or len(intent) > 16_000 or len(source_text) > 100_000
        or type(feedback_limit) is not int or not 0 <= feedback_limit <= 3
        or type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 16_384
        or type(request_token_budget) is not int or not 1 <= request_token_budget <= 200_000
        or type(max_total_provider_calls) is not int or not 1 <= max_total_provider_calls <= 4
        or feedback_limit + 1 > max_total_provider_calls
        or type(max_total_estimated_tokens) is not int
        or not 1 <= max_total_estimated_tokens <= 400_000
        or isinstance(deadline_seconds, bool)
        or not isinstance(deadline_seconds, (int, float))
        or not math.isfinite(deadline_seconds) or not 0 < deadline_seconds <= 86_400
    ):
        raise ValueError("extraction run inputs exceed bounded one-record limits")


def prepare_extraction(
    candidate: ExtractionCandidate, *, source: SourceDocument, intent: str,
    selection: CompletionSelection, feedback_limit: int = 0,
    max_output_tokens: int = 4096, request_token_budget: int = 32_000,
    max_total_provider_calls: int = 1, max_total_estimated_tokens: int = 32_000,
    deadline_seconds: float = 120.0,
) -> PreparedExtractionRun:
    """Freeze the validated candidate and run limits in one serializable envelope."""
    return PreparedExtractionRun.model_validate_json(PreparedExtractionRun(
        candidate=candidate, source=source, intent=intent, selection=selection,
        feedback_limit=feedback_limit, max_output_tokens=max_output_tokens,
        request_token_budget=request_token_budget,
        max_total_provider_calls=max_total_provider_calls,
        max_total_estimated_tokens=max_total_estimated_tokens,
        deadline_seconds=deadline_seconds,
    ).model_dump_json())
