"""Serializable, exact inputs and outputs at the generation boundary."""

from __future__ import annotations

from ..core.models import FrozenModel
from ..core.reports import StageReport
from datamodel_workflow.datamodel.validation.check_outcome import CheckEvidence

from typing import Annotated, Literal, Self

from datamodel_workflow.core.completion import Message as Message, Usage as Usage

from pydantic import Field, model_validator

from datamodel_workflow.core.text_references import (
    DocumentRef,
    TextSha256,
)
from datamodel_workflow.knowledge.examples import AcceptedResultRevision
from datamodel_workflow.core.limits import (
    MAX_ACCEPTED_EXAMPLES,
)


class WorkflowContextChoice(FrozenModel):
    """Per-attempt choices bounded by installed project and workflow policy."""

    knowledge_mode: Literal["full", "ranked"] = "full"
    materials: (
        dict[Annotated[str, Field(min_length=1, max_length=120)], DocumentRef] | None
    ) = Field(default=None, exclude_if=lambda value: value is None)
    example_count: int | None = Field(
        default=None, ge=0, le=MAX_ACCEPTED_EXAMPLES, strict=True
    )
    interpretation_allowed: bool | None = None
    schema_term_mode: Literal["extend_owned", "existing_only"] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )


class CompletionSelection(FrozenModel):
    """Exact provider, model, and billed connection for a completion run."""

    provider: Literal["openai", "google", "kisski", "anthropic", "test"]
    model: str = Field(min_length=1)
    connection_id: str = Field(default="installation", min_length=1, max_length=120)
    connection_mode: Literal["api", "local"] = "api"
    provider_session_retention: Literal["provider"] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )

    @model_validator(mode="after")
    def exact_model_id(self) -> Self:
        if self.model != self.model.strip():
            raise ValueError("use the exact model ID")
        return self


class SourceSection(FrozenModel):
    text: str
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, ge=0)

    @model_validator(mode="after")
    def valid_range(self) -> Self:
        if self.start > self.end or self.end - self.start != len(self.text):
            raise ValueError("source section offsets do not match its text")
        return self


class PreparedExampleSource(FrozenModel):
    document: DocumentRef
    accepted: AcceptedResultRevision | None
    accepted_output_sha256: TextSha256
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )


class GenerationTurn(FrozenModel):
    messages: tuple[Message, ...]
    raw_response: str
    assistant_message: Message | None = None
    usage: Usage
    report: StageReport
    check_evidence: CheckEvidence | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
