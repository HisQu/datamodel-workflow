"""Validate and serialize the frozen inputs for an extraction preview."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, Literal, Self

from pydantic import Field, SerializerFunctionWrapHandler, field_serializer, model_validator
from gta.completion import Message

from ..content_hash import json_sha256
from ..errors import IntegrityViolation
from ..generation.context import CompletionSelection
from ..generation.prompts import validate_followup_messages
from ..generation.stages.modelling import SourceDocument
from ..text_references import TextSha256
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
    messages: tuple[Message, ...] | None = Field(default=None, exclude_if=lambda value: value is None)
    messages_sha256: TextSha256 | None = Field(default=None, exclude_if=lambda value: value is None)
    messages_input_sha256: TextSha256 | None = Field(default=None, exclude_if=lambda value: value is None)

    @field_serializer("candidate", mode="wrap")
    def original_candidate_fields(self, value: ExtractionCandidate, handler: SerializerFunctionWrapHandler) -> dict[str, object]:
        serialized: dict[str, object] = handler(value)
        if value.resolved_prompt_sha256 is None:
            serialized.pop("resolved_prompt_sha256", None)
        return serialized

    @model_validator(mode="after")
    def bounded_frozen_inputs(self) -> Self:
        if (not self.intent.strip() or len(self.intent) > self.max_intent_characters
                or len(self.source.text) > self.max_source_characters):
            raise ValueError("extraction inputs exceed configured text limits")
        verify_candidate(self.candidate)
        if self.messages is not None and (not self.messages or any(
            message.role not in {"system", "developer", "user"} or not message.content
            for message in self.messages
        )):
            raise ValueError("frozen extraction messages need nonempty authored role messages")
        if self.messages is not None:
            require_frozen_messages(self)
        elif self.messages_sha256 is not None or self.messages_input_sha256 is not None:
            raise ValueError("frozen extraction message hashes have no recorded messages")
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
    from .engine import render_extraction_messages
    messages = render_extraction_messages(candidate, source, intent)
    return deepcopy(PreparedExtractionRun(
        candidate=candidate, source=source, intent=intent, selection=selection,
        messages=messages, messages_sha256=json_sha256([message.model_dump(mode="json") for message in messages]),
        messages_input_sha256=_message_input_hash(candidate, source, intent),
        **limits.model_dump(include=set(ExtractionLimits.model_fields)),
    ))


def _message_input_hash(candidate: ExtractionCandidate, source: SourceDocument, intent: str) -> str:
    return json_sha256({"candidate_sha256": candidate.candidate_sha256,
                        "source": source.model_dump(mode="json"), "intent": intent})


def require_frozen_messages(prepared: PreparedExtractionRun) -> None:
    if (prepared.messages is None
            or prepared.messages_sha256 != json_sha256([message.model_dump(mode="json") for message in prepared.messages])
            or prepared.messages_input_sha256 != _message_input_hash(prepared.candidate, prepared.source, prepared.intent)):
        raise IntegrityViolation("frozen extraction messages differ from their recorded inputs or content")
