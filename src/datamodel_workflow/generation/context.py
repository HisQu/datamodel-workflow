"""Serializable, exact inputs and outputs at the generation boundary."""

from __future__ import annotations

from typing import Literal, Self

from gta.completion import Message, Usage, connection_capabilities
from gta.completion.models import ConnectionMode
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..content_hash import json_sha256
from ..projects.context import DatamodelSnapshotRef
from ..text_references import (
    DocumentRef,
    TextSha256,
    require_document_text,
    validate_text_span,
)
from .completion_config import SYNTHETIC_COMPLETIONS
from .applicability import RecipeApplicability
from .examples import AcceptedExampleRevision, Example
from .limits import (
    DEFAULT_RUN_LIMITS,
    MAX_ACCEPTED_EXAMPLES,
    OutputChoice,
    PositiveTokenCount,
    RunLimits,
    WorkflowFeedbackLimit,
)
from .prompts import PromptMessage, PromptSource, ResolvedPromptBlock


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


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


def require_annotation_sections(
    document: DocumentRef, text: str, sections: tuple[SourceSection, ...]
) -> None:
    require_document_text(document, text)
    next_start = 0
    for index, section in enumerate(sections):
        if section.start != next_start:
            raise ValueError("source sections do not exactly recompose the document")
        if section.end > len(text) or text[section.start : section.end] != section.text:
            raise ValueError("section does not match the exact document revision")
        if section.text:
            validate_text_span(text, section.start, section.end)
        next_start = section.end + 1
        if index < len(sections) - 1 and text[section.end : next_start] != "\n":
            raise ValueError("source sections require one newline separator")
    if sections[-1].end != len(text):
        raise ValueError("source sections leave document text unmatched")


class AnnotationInput(FrozenModel):
    document: DocumentRef
    document_text: str
    intent: str = Field(min_length=1)
    header: SourceSection
    subentries: tuple[SourceSection, ...] = ()
    snapshot: DatamodelSnapshotRef
    selection: CompletionSelection
    configuration_sha256: TextSha256
    guidelines: str = Field(min_length=1)
    context_text: str = ""
    context_identity_sha256: TextSha256 | None = None
    examples: tuple[Example, ...] = ()
    example_selection_reason: str | None = None
    example_requested_count: int | None = Field(
        default=None,
        ge=1,
        le=MAX_ACCEPTED_EXAMPLES,
        exclude_if=lambda value: value is None,
    )
    example_selection_warnings: tuple[str, ...] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    context_choice: WorkflowContextChoice | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    feedback_limit: WorkflowFeedbackLimit = DEFAULT_RUN_LIMITS.feedback_limit
    max_output_tokens: PositiveTokenCount | None = None
    estimated_output_tokens: PositiveTokenCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    request_token_budget: PositiveTokenCount | None = None
    temperature: float | None = None

    @model_validator(mode="after")
    def exact_source(self) -> Self:
        if not self.intent.strip():
            raise ValueError("annotation intent must contain text")
        require_annotation_sections(
            self.document, self.document_text, (self.header, *self.subentries)
        )
        if self.context_text and self.context_identity_sha256 is None:
            raise ValueError("selected knowledge context needs its index identity")
        if any(
            example.document.project_id != self.document.project_id
            for example in self.examples
        ):
            raise ValueError("examples must belong to the same project")
        for example in self.examples:
            require_document_text(example.document, example.source_text)
            if example.snapshot_sha256 != self.snapshot.closure_sha256:
                raise ValueError("example snapshot differs from annotation snapshot")
        return self


class PreparedExampleSource(FrozenModel):
    document: DocumentRef
    accepted: AcceptedExampleRevision | None
    accepted_output_sha256: TextSha256
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )


def prepared_example_sources(
    examples: tuple[Example, ...],
) -> tuple[PreparedExampleSource, ...]:
    return tuple(
        PreparedExampleSource(
            document=example.document,
            accepted=example.accepted,
            accepted_output_sha256=json_sha256(example.accepted_output),
            evidence_documents=example.evidence_documents,
        )
        for example in examples
    )


class PreparedRun(FrozenModel):
    """Persist this before a provider call; exact messages survive later prompt edits."""

    document: DocumentRef
    intent: str = Field(min_length=1)
    header: SourceSection
    subentries: tuple[SourceSection, ...]
    snapshot: DatamodelSnapshotRef
    selection: CompletionSelection
    configuration_sha256: TextSha256
    prompt_source: PromptSource
    prompt_set_id: str
    prompt_id: str
    prompt_sha256: TextSha256
    applicability: RecipeApplicability | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    messages: tuple[Message, ...]
    feedback: tuple[PromptMessage, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    finish: tuple[Message, ...] = Field(default=(), exclude_if=lambda value: not value)
    resolved_block_sources: dict[str, ResolvedPromptBlock] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    context_identity_sha256: TextSha256 | None
    example_documents: tuple[DocumentRef, ...]
    example_selection_reason: str | None
    example_requested_count: int | None = Field(
        default=None,
        ge=1,
        le=MAX_ACCEPTED_EXAMPLES,
        exclude_if=lambda value: value is None,
    )
    example_selection_warnings: tuple[str, ...] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    example_sources: tuple[PreparedExampleSource, ...] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    context_choice: WorkflowContextChoice | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    allowed_labels: tuple[str, ...]
    feedback_limit: WorkflowFeedbackLimit
    max_output_tokens: PositiveTokenCount | None
    estimated_output_tokens: PositiveTokenCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    request_token_budget: PositiveTokenCount | None
    estimated_prompt_tokens: int = Field(ge=0)
    temperature: float | None

    @property
    def run_limits(self) -> RunLimits:
        return RunLimits.from_model(self)

    @model_validator(mode="after")
    def pinned_source(self) -> Self:
        sections = (self.header, *self.subentries)
        require_annotation_sections(
            self.document, "\n".join(section.text for section in sections), sections
        )
        if not self.allowed_labels:
            raise ValueError("prepared annotation needs allowed labels")
        OutputChoice(
            max_output_tokens=self.max_output_tokens,
            estimated_output_tokens=self.estimated_output_tokens,
        )
        return self


class AnnotationEntity(FrozenModel):
    type: str
    value: str
    start: int | None = None
    end: int | None = None


class AnnotationDraft(FrozenModel):
    header: tuple[AnnotationEntity, ...]
    subentries: tuple[tuple[AnnotationEntity, ...], ...]


class AnnotationIssue(FrozenModel):
    code: str
    location: str
    message: str


class ValidationReport(FrozenModel):
    valid: bool
    issues: tuple[AnnotationIssue, ...] = ()


class GenerationTurn(FrozenModel):
    messages: tuple[Message, ...]
    raw_response: str
    assistant_message: Message | None = None
    usage: Usage
    report: ValidationReport


class StageResult(FrozenModel):
    status: Literal["valid", "needs_review"]
    draft: AnnotationDraft | None
    report: ValidationReport
    section_spans: tuple[tuple[int, int], ...] = Field(min_length=1)
    turns: tuple[GenerationTurn, ...]
