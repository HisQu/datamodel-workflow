"""Serializable, exact inputs and outputs at the generation boundary."""

from __future__ import annotations

import re
from typing import Literal, Self

from gta.completion import Message, Usage
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..projects.context import DatamodelSnapshotRef
from ..text_references import (
    DocumentRef,
    TextSha256,
    require_document_text,
    validate_text_span,
)
from .examples import Example


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class CompletionSelection(FrozenModel):
    """New GTA capability; legacy ModelSelection keeps its narrower providers."""

    provider: Literal["openai", "google", "kisski", "anthropic", "test"]
    model: str = Field(min_length=1)

    @model_validator(mode="after")
    def consistent_test_mode(self) -> Self:
        if self.model != self.model.strip():
            raise ValueError("use the exact model ID")
        if (self.provider == "test") != (self.model == "test"):
            raise ValueError("test mode requires provider and model 'test'")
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


def _require_sections(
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
    feedback_limit: int = Field(default=1, ge=0, le=3, strict=True)
    max_output_tokens: int | None = Field(default=None, gt=0)
    request_token_budget: int | None = Field(default=None, ge=1, strict=True)
    temperature: float | None = None

    @model_validator(mode="after")
    def exact_source(self) -> Self:
        if not self.intent.strip():
            raise ValueError("annotation intent must contain text")
        _require_sections(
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


class PromptSource(FrozenModel):
    repository: str
    commit_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    path: str
    scope: Literal["default", "personal"]
    owner_id: str | None = None

    @model_validator(mode="after")
    def personal_owner(self) -> Self:
        if (self.scope == "personal") != (self.owner_id is not None):
            raise ValueError("personal prompts need an owner; defaults have none")
        if (
            re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repository) is None
            or not self.path
            or self.path.startswith("/")
            or any(part in {"", ".", ".."} for part in self.path.split("/"))
        ):
            raise ValueError("prompt source must identify a repository-relative path")
        return self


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
    messages: tuple[Message, ...]
    context_identity_sha256: TextSha256 | None
    example_documents: tuple[DocumentRef, ...]
    example_selection_reason: str | None
    allowed_labels: tuple[str, ...]
    feedback_limit: int = Field(strict=True, ge=0, le=3)
    max_output_tokens: int | None
    request_token_budget: int | None = Field(ge=1)
    estimated_prompt_tokens: int = Field(ge=0)
    temperature: float | None

    @model_validator(mode="after")
    def pinned_source(self) -> Self:
        sections = (self.header, *self.subentries)
        _require_sections(
            self.document, "\n".join(section.text for section in sections), sections
        )
        if not self.allowed_labels:
            raise ValueError("prepared annotation needs allowed labels")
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
