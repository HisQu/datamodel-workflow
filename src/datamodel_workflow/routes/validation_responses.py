"""Public draft validation reports and prospective composition identities."""

from typing import Literal

from pydantic import BaseModel

from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.datamodel.validation.models import (
    CQResult,
    RegressionResult,
    SectionResult,
    ShapeSuggestion,
)


class ValidationReportView(BaseModel):
    report_sha256: str
    input_hashes: dict[str, str]
    syntax: SectionResult
    vocabulary: SectionResult
    shape_syntax: SectionResult
    shacl: SectionResult
    catalogue: SectionResult
    cqs: tuple[CQResult, ...]
    robot: SectionResult
    regressions: tuple[RegressionResult, ...]
    tool_versions: dict[str, str]
    shape_suggestions: tuple[ShapeSuggestion, ...]
    unsupported_derivations: tuple[str, ...]
    blocking: bool


class DraftValidationResponse(BaseModel):
    kind: Literal["draft_validation"]
    source_trust: Literal["client_supplied_unverified"]
    release_eligible: Literal[False]
    report: ValidationReportView


class CompositionRdfIdentity(BaseModel):
    path: str
    sha256: str
    format: Literal["turtle", "nt"]


class CompositionMember(BaseModel):
    member_id: str
    revision: str
    source: DocumentRef
    rdf_path: str
    rdf_sha256: str
    rdf_format: Literal["turtle", "nt"]
    member_sha256: str


class CompositionChange(BaseModel):
    kind: Literal["add", "replace", "remove"]
    member_id: str
    expected_member_sha256: str | None


class DraftComposition(BaseModel):
    snapshot_revision: str
    prior_manifest_sha256: str
    manifest_sha256: str
    dataset_sha256: str
    abox: CompositionRdfIdentity
    members: list[CompositionMember]
    changes: list[CompositionChange]


class DraftIntegrationResponse(BaseModel):
    kind: Literal["draft_integration_validation"]
    source_trust: Literal["client_supplied_unverified"]
    release_eligible: Literal[False]
    composition: DraftComposition
    check_sha256: str
    report: ValidationReportView
