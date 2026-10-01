"""Cited AI findings over exact workflow artifacts, without review authority."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal, Self

from pydantic import BaseModel, Field, field_validator, model_validator

from ...content_hash import json_sha256
from ...text_references import TextSha256
from ..context import AnnotationIssue, FrozenModel
from ..prompts import PREPARED_INPUTS, SavedArtifactKind
from .modelling import parse_proposal

ArtifactKind = Literal["annotations", SavedArtifactKind]


class SavedArtifactOrigin(FrozenModel):
    """Original saved event; a recipe alias never becomes its producer."""

    thread_id: str = Field(min_length=1, max_length=120)
    attempt_id: str = Field(min_length=1, max_length=120)
    item_id: str = Field(min_length=1, max_length=180)
    stage_id: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_-]*$")
    sha256: TextSha256
    created_at: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None
    )
    draft_revision: int | None = Field(
        default=None, ge=1, strict=True, exclude_if=lambda value: value is None
    )

    @field_validator("created_at")
    @classmethod
    def timestamp_has_zone(cls, value: str | None) -> str | None:
        if (
            value is not None
            and datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is None
        ):
            raise ValueError("saved artifact timestamp must include its timezone")
        return value


class ArtifactRef(FrozenModel):
    producer_id: str = Field(min_length=1)
    kind: ArtifactKind
    sha256: TextSha256
    origin: SavedArtifactOrigin | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def known_producer(self) -> Self:
        if (
            self.producer_id not in PREPARED_INPUTS
            and re.fullmatch(r"[a-z][a-z0-9_-]*", self.producer_id) is None
        ):
            raise ValueError("artifact producer must be a stage ID or prepared input")
        source = PREPARED_INPUTS.get(self.producer_id)
        if source is not None and self.kind != source[0]:
            raise ValueError(f"{self.producer_id} can only produce {source[0]}")
        if self.origin is not None and (
            self.producer_id != self.origin.stage_id
            or self.sha256 != self.origin.sha256
        ):
            raise ValueError("artifact reference differs from its saved origin")
        return self


def artifact_ref(
    producer_id: str,
    kind: ArtifactKind,
    payload: BaseModel | object,
    *,
    origin: SavedArtifactOrigin | None = None,
) -> ArtifactRef:
    """Use the same canonical JSON identity for saved and assessed stage outputs."""
    value = (
        payload.model_dump(mode="json") if isinstance(payload, BaseModel) else payload
    )
    return ArtifactRef(
        producer_id=producer_id, kind=kind, sha256=json_sha256(value), origin=origin
    )


class AssessmentCitation(FrozenModel):
    input: Literal["artifact", "verification"]
    pointer: str = Field(min_length=1, max_length=500, pattern=r"^/")
    quote: str = Field(min_length=1, max_length=20_000)


class AssessmentFinding(FrozenModel):
    severity: Literal["info", "concern", "critical"]
    observation: str = Field(min_length=1, max_length=4_000)
    rationale: str = Field(min_length=1, max_length=8_000)
    recommendation: str | None = Field(default=None, max_length=4_000)
    citations: tuple[AssessmentCitation, ...] = Field(min_length=1, max_length=20)


class AssessmentProposal(FrozenModel):
    summary: str = Field(min_length=1, max_length=20_000)
    findings: tuple[AssessmentFinding, ...] = Field(default=(), max_length=100)


class AssessedArtifact(FrozenModel):
    target: ArtifactRef
    verification: ArtifactRef | None = None
    assessment: AssessmentProposal

    @model_validator(mode="after")
    def verified_reference(self) -> Self:
        if self.target.kind == "verification":
            raise ValueError("AI assessment target must be a proposed artifact")
        if self.verification is not None and self.verification.kind != "verification":
            raise ValueError("assessment verification reference needs a checker report")
        return self


def parse_assessment(
    raw: str,
) -> tuple[AssessmentProposal | None, tuple[AnnotationIssue, ...]]:
    return parse_proposal(raw, "ai_review", AssessmentProposal)


def _pointed_string(payload: object, pointer: str) -> str | None:
    current: Any = payload
    for token in pointer.split("/")[1:]:
        if re.search(r"~(?![01])", token):
            return None
        key = token.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict):
            if key not in current:
                return None
            current = current[key]
        elif isinstance(current, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", key) or int(key) >= len(current):
                return None
            current = current[int(key)]
        else:
            return None
    return current if isinstance(current, str) else None


def validate_assessment_citations(
    proposal: AssessmentProposal,
    *,
    artifact_payload: dict[str, object] | list[object],
    verification_payload: dict[str, object] | None = None,
) -> tuple[AnnotationIssue, ...]:
    """Reject invented quotes and references outside the bound producer outputs."""
    issues: list[AnnotationIssue] = []
    for finding_index, finding in enumerate(proposal.findings):
        for citation_index, citation in enumerate(finding.citations):
            payload = (
                artifact_payload
                if citation.input == "artifact"
                else verification_payload
            )
            value = (
                _pointed_string(payload, citation.pointer)
                if payload is not None
                else None
            )
            if value is None or citation.quote not in value:
                issues.append(
                    AnnotationIssue(
                        code="invalid_assessment_citation",
                        location=f"findings.{finding_index}.citations.{citation_index}",
                        message="citation does not quote its exact bound artifact or report field",
                    )
                )
    return tuple(issues)
