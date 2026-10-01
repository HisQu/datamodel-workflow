"""Validate and serialize the frozen inputs for an extraction preview."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, Literal, Self

from pydantic import (
    Field,
    SerializerFunctionWrapHandler,
    field_serializer,
    model_validator,
)
from gta.completion import Message

from datamodel_workflow.core.content_hash import json_sha256
from ..corpus.mapping import MappingRecipe
from datamodel_workflow.core.errors import IntegrityViolation
from ..generation.context import CompletionSelection
from ..generation.applicability import require_applicable_sources
from ..generation.token_accounting import output_reservation_tokens
from ..generation.limits import OutputChoice
from ..generation.prompts import validate_followup_messages
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import TextSha256
from .candidate import (
    ExtractionContract,
    MappingCandidate,
    verify_candidate,
    verify_recorded_candidate,
)
from .config import ExtractionLimits
from .release import ExtractionReleaseRef


def extraction_input_sha256(value: Mapping[str, Any], candidate_sha256: str) -> str:
    """Bind one run's small inputs to its separately frozen candidate identity."""
    return json_sha256(
        {
            **{
                key: item
                for key, item in value.items()
                if key not in {"candidate", "kind"}
            },
            "candidate_sha256": candidate_sha256,
        }
    )


def extraction_configuration_sha256(prepared: PreparedExtractionRun) -> str:
    """Compare frozen execution policy independently of document-specific rendering."""
    return extraction_input_sha256(
        prepared.model_dump(
            mode="json",
            exclude={
                "candidate",
                "source",
                "messages",
                "messages_sha256",
                "messages_input_sha256",
            },
        ),
        prepared.candidate.candidate_sha256,
    )


class PreparedExtractionRun(ExtractionLimits):
    kind: Literal["extraction"] = "extraction"
    candidate: ExtractionContract
    source: SourceDocument
    intent: str = Field(min_length=1)
    selection: CompletionSelection | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    mapping_recipe: MappingRecipe | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    release: ExtractionReleaseRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    messages: tuple[Message, ...] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    messages_sha256: TextSha256 | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    messages_input_sha256: TextSha256 | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @field_serializer("candidate", mode="wrap")
    def original_candidate_fields(
        self, value: ExtractionContract, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        serialized: dict[str, object] = handler(value)
        if isinstance(value, MappingCandidate) and value.recipe_source is None:
            serialized.pop("recipe_source", None)
        return serialized

    @model_validator(mode="after")
    def bounded_frozen_inputs(self) -> Self:
        if (
            not self.intent.strip()
            or len(self.intent) > self.max_intent_characters
            or len(self.source.text) > self.max_source_characters
        ):
            raise ValueError("extraction inputs exceed configured text limits")
        verify_recorded_candidate(self.candidate)
        if (self.selection is None) == (self.mapping_recipe is None):
            raise ValueError(
                "Extraction needs either a provider selection or a deterministic mapping recipe."
            )
        if self.selection is not None:
            OutputChoice(
                max_output_tokens=self.max_output_tokens,
                estimated_output_tokens=self.estimated_output_tokens,
            )
        if isinstance(self.candidate, MappingCandidate):
            if (
                self.mapping_recipe is None
                or self.mapping_recipe.sha256 != self.candidate.recipe_sha256
            ):
                raise ValueError("Mapping candidate needs its exact frozen recipe.")
        elif self.mapping_recipe is not None:
            raise ValueError(
                "Prompt extraction cannot substitute a deterministic mapping recipe."
            )
        if (
            self.release is not None
            and self.release.candidate_sha256 != self.candidate.candidate_sha256
        ):
            raise ValueError("Extraction release belongs to another frozen candidate.")
        if self.release is not None and self.release.recipe_sha256 != (
            self.mapping_recipe.sha256 if self.mapping_recipe is not None else None
        ):
            raise ValueError(
                "Extraction mapping differs from its reviewed release recipe."
            )
        if self.messages is not None and (
            not self.messages
            or any(
                message.role not in {"system", "developer", "user"}
                or not message.content
                for message in self.messages
            )
        ):
            raise ValueError(
                "frozen extraction messages need nonempty authored role messages"
            )
        if self.messages is not None or not isinstance(
            self.candidate, MappingCandidate
        ):
            require_frozen_messages(self)
        elif self.messages_sha256 is not None or self.messages_input_sha256 is not None:
            raise ValueError(
                "frozen extraction message hashes have no recorded messages"
            )
        return self

    @property
    def input_sha256(self) -> str:
        return extraction_input_sha256(
            self.model_dump(mode="json", exclude={"candidate", "kind"}),
            self.candidate.candidate_sha256,
        )


def prepare_extraction(
    candidate: ExtractionContract,
    *,
    source: SourceDocument,
    intent: str,
    selection: CompletionSelection | None,
    limits: ExtractionLimits = ExtractionLimits(),
    mapping_recipe: MappingRecipe | None = None,
    release: ExtractionReleaseRef | None = None,
) -> PreparedExtractionRun:
    """Freeze the validated candidate and run limits in one serializable envelope."""
    verify_candidate(candidate)
    if isinstance(candidate, MappingCandidate):
        if mapping_recipe is not None:
            require_applicable_sources(mapping_recipe.applicability, (source.document,))
        return deepcopy(
            PreparedExtractionRun(
                candidate=candidate,
                source=source,
                intent=intent,
                selection=selection,
                mapping_recipe=mapping_recipe,
                release=release,
                **limits.model_dump(
                    include=set(ExtractionLimits.model_fields),
                    exclude={"estimated_output_tokens"},
                ),
                estimated_output_tokens=(
                    limits.estimated_output_tokens
                    if limits.max_output_tokens is None
                    else None
                ),
            )
        )
    require_applicable_sources(candidate.prompt_set.applicability, (source.document,))
    output_reservation_tokens(limits.max_output_tokens, limits.estimated_output_tokens)
    validate_followup_messages(
        candidate.prompt_set, feedback_limit=limits.feedback_limit
    )
    from .engine import render_extraction_messages

    messages = render_extraction_messages(candidate, source, intent)
    return deepcopy(
        PreparedExtractionRun(
            candidate=candidate,
            source=source,
            intent=intent,
            selection=selection,
            mapping_recipe=mapping_recipe,
            release=release,
            messages=messages,
            messages_sha256=json_sha256(
                [message.model_dump(mode="json") for message in messages]
            ),
            messages_input_sha256=_message_input_hash(candidate, source, intent),
            **limits.model_dump(
                include=set(ExtractionLimits.model_fields),
                exclude={"estimated_output_tokens"},
            ),
            estimated_output_tokens=(
                limits.estimated_output_tokens
                if limits.max_output_tokens is None
                else None
            ),
        )
    )


def _message_input_hash(
    candidate: ExtractionContract, source: SourceDocument, intent: str
) -> str:
    return json_sha256(
        {
            "candidate_sha256": candidate.candidate_sha256,
            "source": source.model_dump(mode="json"),
            "intent": intent,
        }
    )


def require_frozen_messages(prepared: PreparedExtractionRun) -> None:
    if (
        prepared.messages is None
        or prepared.messages_sha256
        != json_sha256(
            [message.model_dump(mode="json") for message in prepared.messages]
        )
        or prepared.messages_input_sha256
        != _message_input_hash(prepared.candidate, prepared.source, prepared.intent)
    ):
        raise IntegrityViolation(
            "frozen extraction messages differ from their recorded inputs or content"
        )
