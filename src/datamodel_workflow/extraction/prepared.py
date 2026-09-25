"""Validate and serialize the frozen inputs for an extraction preview."""

from __future__ import annotations

from copy import deepcopy
from typing import Literal, Self

from pydantic import Field, model_validator

from ..content_hash import json_sha256
from ..generation.context import CompletionSelection, FrozenModel
from ..generation.stages.modelling import SourceDocument
from .candidate import ExtractionCandidate, verify_candidate


class ExtractionLimits(FrozenModel):
    """Caller-owned limits frozen with each extraction attempt."""

    max_source_characters: int = Field(default=100_000, strict=True, ge=1)
    max_intent_characters: int = Field(default=16_000, strict=True, ge=1)
    feedback_limit: int = Field(default=0, strict=True, ge=0)
    max_output_tokens: int = Field(default=4096, strict=True, ge=1)
    request_token_budget: int = Field(default=32_000, strict=True, ge=1)
    max_total_provider_calls: int = Field(default=1, strict=True, ge=1)
    max_total_estimated_tokens: int = Field(default=32_000, strict=True, ge=1)
    deadline_seconds: float = Field(default=120.0, gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def feedback_fits_call_budget(self) -> Self:
        if self.feedback_limit + 1 > self.max_total_provider_calls:
            raise ValueError("extraction feedback exceeds the provider call budget")
        return self


class PreparedExtractionRun(ExtractionLimits):
    kind: Literal["extraction"] = "extraction"
    candidate: ExtractionCandidate
    source: SourceDocument
    intent: str = Field(min_length=1)
    selection: CompletionSelection

    @model_validator(mode="after")
    def bounded_frozen_inputs(self) -> Self:
        if (not self.intent.strip() or len(self.intent) > self.max_intent_characters
                or len(self.source.text) > self.max_source_characters):
            raise ValueError("extraction inputs exceed configured text limits")
        verify_candidate(self.candidate)
        return self

    @property
    def input_sha256(self) -> str:
        return json_sha256({
            **self.model_dump(mode="json", exclude={"candidate", "kind"}),
            "candidate_sha256": self.candidate.candidate_sha256,
        })


def prepare_extraction(
    candidate: ExtractionCandidate, *, source: SourceDocument, intent: str,
    selection: CompletionSelection, limits: ExtractionLimits = ExtractionLimits(),
) -> PreparedExtractionRun:
    """Freeze the validated candidate and run limits in one serializable envelope."""
    return deepcopy(PreparedExtractionRun(
        candidate=candidate, source=source, intent=intent, selection=selection,
        **limits.model_dump(include=set(ExtractionLimits.model_fields)),
    ))
