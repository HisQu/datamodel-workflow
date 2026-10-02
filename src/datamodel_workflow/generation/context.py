"""Serializable, exact inputs and outputs at the generation boundary."""

from __future__ import annotations

from ..core.models import FrozenModel
from ..core.reports import StageReport

from typing import Literal, Self

from gta.completion import Message as Message, Usage as Usage, connection_capabilities
from gta.completion.models import ConnectionMode
from pydantic import Field, model_validator

from datamodel_workflow.core.text_references import (
    DocumentRef,
    TextSha256,
)
from .completion_config import SYNTHETIC_COMPLETIONS
from .examples import AcceptedResultRevision
from .limits import (
    MAX_ACCEPTED_EXAMPLES,
)


class WorkflowContextChoice(FrozenModel):
    """Per-attempt choices bounded by installed project and workflow policy."""

    knowledge_mode: Literal["full", "ranked"] = "full"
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
    def consistent_test_mode(self) -> Self:
        if (
            self.provider_session_retention is not None
            and not connection_capabilities(
                self.provider,
                self.connection_mode,
            ).supports_retained_sessions
        ):
            raise ValueError(
                "selected connection does not support retained provider sessions"
            )
        if self.model != self.model.strip():
            raise ValueError("use the exact model ID")
        synthetic = SYNTHETIC_COMPLETIONS.get(self.provider)
        if synthetic is not None:
            if self.model != synthetic.model:
                raise ValueError(
                    "synthetic mode requires its configured provider and model"
                )
            if self.connection_id != synthetic.connection_id:
                raise ValueError("synthetic mode does not use a personal connection")
            if self.connection_mode != "api":
                raise ValueError("synthetic mode uses its configured mock connection")
        elif self.model in {value.model for value in SYNTHETIC_COMPLETIONS.values()}:
            raise ValueError(
                "synthetic mode requires its configured provider and model"
            )
        if self.connection_mode == "local" and (
            connection_capabilities(self.provider, "local").supported is False
            or self.connection_id == "installation"
        ):
            raise ValueError(
                "local mode requires a supported provider and exact device ID"
            )
        return self

    @property
    def completion_mode(self) -> ConnectionMode:
        """Resolve configured synthetic mode while retaining the saved selection wire."""
        synthetic = SYNTHETIC_COMPLETIONS.get(self.provider)
        return (
            synthetic.connection_mode if synthetic is not None else self.connection_mode
        )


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


class AnnotationEntity(FrozenModel):
    type: str
    value: str
    start: int | None = None
    end: int | None = None


class AnnotationDraft(FrozenModel):
    header: tuple[AnnotationEntity, ...]
    subentries: tuple[tuple[AnnotationEntity, ...], ...]


class GenerationTurn(FrozenModel):
    messages: tuple[Message, ...]
    raw_response: str
    assistant_message: Message | None = None
    usage: Usage
    report: StageReport
