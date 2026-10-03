"""Cited AI findings over exact workflow artifacts, without review authority."""

from __future__ import annotations

from datamodel_workflow.core.artifacts import ArtifactRef

import re
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from datamodel_workflow.core.reports import Issue
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.proposals import parse_proposal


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
) -> tuple[AssessmentProposal | None, tuple[Issue, ...]]:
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
) -> tuple[Issue, ...]:
    """Reject invented quotes and references outside the bound producer outputs."""
    issues: list[Issue] = []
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
                    Issue(
                        code="invalid_assessment_citation",
                        location=f"findings.{finding_index}.citations.{citation_index}",
                        message="citation does not quote its exact bound artifact or report field",
                    )
                )
    return tuple(issues)
