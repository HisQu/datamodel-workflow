"""Validate and serialize the frozen inputs for an extraction preview."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from ..content_hash import json_sha256
from ..generation.context import CompletionSelection
from ..generation.prompts import validate_followup_messages
from ..generation.stages.modelling import SourceDocument
from .candidate import ExtractionCandidate, verify_candidate
from .config import ExtractionLimits


def extraction_input_sha256(value: Mapping[str, Any], candidate_sha256: str) -> str:
    """Bind one run's small inputs to its separately frozen candidate identity."""
    return json_sha256({
        **{key: item for key, item in value.items() if key not in {"candidate", "kind"}},
        "candidate_sha256": candidate_sha256,
    })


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
        return extraction_input_sha256(
            self.model_dump(mode="json", exclude={"candidate", "kind"}),
            self.candidate.candidate_sha256,
        )


def prepare_extraction(
    candidate: ExtractionCandidate, *, source: SourceDocument, intent: str,
    selection: CompletionSelection, limits: ExtractionLimits = ExtractionLimits(),
) -> PreparedExtractionRun:
    """Freeze the validated candidate and run limits in one serializable envelope."""
    validate_followup_messages(candidate.prompt_set, feedback_limit=limits.feedback_limit)
    return deepcopy(PreparedExtractionRun(
        candidate=candidate, source=source, intent=intent, selection=selection,
        **limits.model_dump(include=set(ExtractionLimits.model_fields)),
    ))
