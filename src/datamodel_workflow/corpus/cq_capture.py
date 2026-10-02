"""Project-shared CQ-Manager evidence captured as ordinary source revisions."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef, TextSha256
from .config import CorpusPolicy
from .models import CorpusReadAccessDenied, SourceRevision


class CQManagerCaptureConfig(FrozenModel):
    enabled: bool = False
    base_url: str | None = None
    remote_project_id: UUID | None = Field(default=None, strict=False)
    timeout_seconds: float = Field(default=10, gt=0, le=30)
    max_response_bytes: int = Field(default=50_000, ge=1024, le=100_000)

    @field_validator("base_url")
    @classmethod
    def installed_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or any(character.isspace() for character in value)
        ):
            raise ValueError("CQ-Manager must use an installed HTTP(S) endpoint")
        return value.rstrip("/")

    @model_validator(mode="after")
    def enabled_binding(self) -> CQManagerCaptureConfig:
        if self.enabled and (self.base_url is None or self.remote_project_id is None):
            raise ValueError("enabled capture needs an endpoint and remote project")
        return self


class CQCaptureRequest(FrozenModel):
    question_id: UUID = Field(strict=False)
    operation_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    visibility: Literal["project"]
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def meaningful_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("capture reason needs text")
        return value


class CQCaptureMetadata(FrozenModel):
    source: Literal["cq_manager"] = "cq_manager"
    visibility: Literal["project"] = "project"
    question_id: UUID
    remote_project_id: UUID
    endpoint: str
    remote_version: int | None
    raw_sha256: TextSha256
    remote_created_at: None = None
    remote_updated_at: None = None


class CQCaptureResult(FrozenModel):
    document: DocumentRef
    captured_by: str
    captured_at: datetime
    evidence: CQCaptureMetadata


class _Project(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: UUID


class _Group(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project: _Project


class _Question(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: UUID
    question: str = Field(min_length=1, max_length=2000)
    group: _Group
    versionNumber: int | None = Field(default=None, strict=True, ge=0)


def require_capture_access(
    config: CQManagerCaptureConfig,
    policy: CorpusPolicy,
    scope: ThreadScope,
    installed_project_id: str,
) -> None:
    if not config.enabled:
        raise InvalidRequest("CQ capture is disabled", code="cq.capture.disabled")
    if scope.project_id != installed_project_id or not policy.allows_edit(
        scope.owner_id
    ):
        raise CorpusReadAccessDenied("project-shared source capture access denied")


def capture_document_id(request: CQCaptureRequest, scope: ThreadScope) -> str:
    return f"cq-manager-{utf8_sha256(scope.owner_id)}-{request.operation_id}"


def capture_sections(
    raw: bytes, request: CQCaptureRequest, config: CQManagerCaptureConfig
) -> tuple[str, str]:
    try:
        text = raw.decode("utf-8")
        detail = _Question.model_validate_json(text)
    except (ValueError, RecursionError):
        raise InvalidRequest(
            "CQ-Manager returned invalid question evidence", code="cq.capture.response"
        ) from None
    if (
        detail.id != request.question_id
        or detail.group.project.id != config.remote_project_id
    ):
        raise CorpusReadAccessDenied(
            "CQ-Manager evidence is outside the installed project"
        )
    metadata = CQCaptureMetadata(
        question_id=detail.id,
        remote_project_id=detail.group.project.id,
        endpoint=config.base_url or "",
        remote_version=detail.versionNumber,
        raw_sha256=utf8_sha256(text),
    )
    # Raw JSON includes only reported evidence; ratings and examples confer no approval.
    return metadata.model_dump_json(), text


def captured_result(revision: SourceRevision) -> CQCaptureResult:
    if len(revision.sections) != 2:
        raise InvalidRequest(
            "Saved capture evidence is invalid", code="cq.capture.saved"
        )
    try:
        metadata = CQCaptureMetadata.model_validate_json(revision.sections[0])
    except ValueError:
        raise InvalidRequest(
            "Saved capture evidence is invalid", code="cq.capture.saved"
        ) from None
    if metadata.raw_sha256 != utf8_sha256(revision.sections[1]):
        raise InvalidRequest(
            "Saved capture evidence is invalid", code="cq.capture.saved"
        )
    return CQCaptureResult(
        document=revision.document,
        captured_by=revision.author_id,
        captured_at=revision.created_at,
        evidence=metadata,
    )
