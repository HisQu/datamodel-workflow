from __future__ import annotations

import re
from typing import Literal, Optional, Self

from pydantic import BaseModel, Field, field_validator, model_validator
from .ontology_contracts import OntologyGeneratedData
from .ontology_refs import OntologyVersionIdentity
from .routes.ontology_responses import OntologyViewerModel as OntologyViewerModel


def _coalesce_ontology_identity(
    value: object,
    *,
    branch_field: str,
    version_field: str,
    default_version: str | None = None,
) -> object:
    if not isinstance(value, dict):
        return value
    data = dict(value)
    nested = data.get("ontology_identity")
    if nested is None:
        if version_field not in data and default_version is None:
            return data
        identity = OntologyVersionIdentity.model_validate({
            "branch": data.get(branch_field, "main"),
            "version": data.get(version_field, default_version),
        })
    else:
        identity = OntologyVersionIdentity.model_validate(nested)
        if branch_field in data:
            legacy_branch = OntologyVersionIdentity(
                branch=data[branch_field],
                version=identity.version,
            ).branch
            if legacy_branch != identity.branch:
                raise ValueError(
                    f"{branch_field} conflicts with ontology_identity.branch."
                )
        if version_field in data:
            legacy_identity = OntologyVersionIdentity(
                branch=identity.branch,
                version=data[version_field],
            )
            if legacy_identity.version != identity.version:
                raise ValueError(
                    f"{version_field} conflicts with ontology_identity.version."
                )
    data["ontology_identity"] = identity
    data[branch_field] = identity.branch
    data[version_field] = identity.version
    return data


class AnnotationReviewRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"


class AnnotationCopyDraftRequest(BaseModel):
    regest_id: str
    source_version: str
    target_version: str
    branch: str = "main"

    @field_validator("source_version", "target_version", mode="before")
    @classmethod
    def _normalize_version(cls, value: object) -> str:
        normalized = str(value or "").strip()
        return normalized.removeprefix("v")


class AnnotationAcceptRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    header_entities: list[dict[str, object]]
    subentry_entities: list[dict[str, object]]


class AnnotationRejectRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"


class OntologyFileUpload(BaseModel):
    id: str
    ttl_content: str


class OntologyUploadRequest(BaseModel):
    ontology_identity: OntologyVersionIdentity
    ontology_files: list[OntologyFileUpload]
    annotation_labels: Optional[list[str]] = None
    version: str
    changelog_entry: str
    branch: str = "main"
    commit_prefix: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def _resolve_ontology_identity(cls, value: object) -> object:
        return _coalesce_ontology_identity(
            value,
            branch_field="branch",
            version_field="version",
        )


class OntologyBranchCreateRequest(BaseModel):
    ontology_identity: OntologyVersionIdentity
    branch_slug: str
    branch_name: Optional[str] = None
    version: str = "0.1.0"
    ontology_files: list[OntologyFileUpload]
    annotation_labels: Optional[list[str]] = None
    changelog_entry: str

    @model_validator(mode="before")
    @classmethod
    def _resolve_ontology_identity(cls, value: object) -> object:
        return _coalesce_ontology_identity(
            value,
            branch_field="branch_slug",
            version_field="version",
            default_version="0.1.0",
        )

    @field_validator("version", mode="before")
    @classmethod
    def _normalize_initial_version(cls, value: object) -> str:
        normalized = str(value or "").strip().removeprefix("v")
        if not re.fullmatch(r"\d+\.\d+\.\d+", normalized):
            raise ValueError("Version must use semantic version format, e.g. 0.1.0.")
        return normalized


class OntologyBranchImportRequest(BaseModel):
    source_branch: str
    target_branch: str = "main"
    import_all: bool = False
    regest_ids: Optional[list[str]] = None

    @field_validator("regest_ids", mode="before")
    @classmethod
    def _normalize_regest_ids(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        if not isinstance(value, list):
            raise ValueError("regest_ids must be a list.")
        normalized: list[str] = []
        seen = set()
        for item in value:
            regest_id = str(item or "").strip()
            if regest_id and regest_id not in seen:
                seen.add(regest_id)
                normalized.append(regest_id)
        return normalized

    @model_validator(mode="after")
    def _require_ids_for_subset(self) -> Self:
        if not self.import_all and not self.regest_ids:
            raise ValueError("Provide regest_ids or set import_all to true.")
        return self


class OntologyLabelOptionsRequest(BaseModel):
    branch: str = "main"
    ontology_files: list[OntologyFileUpload]


class OntologyReviewRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"


class OntologyReviewResponse(BaseModel):
    success: bool
    data: OntologyGeneratedData


# Source snippet and target ontology versions are separate merge request fields.
class OntologyMergeReviewRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    target_ontology_version: str


class OntologyMergeTboxUpdateRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    tbox: str


class OntologyMergeAboxUpdateRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    abox: str


# structural validation, rdf-specific validation happens in merge service
class OntologyMergeDecision(BaseModel):
    operation: Literal["add", "merge", "reject"]
    source_iri: str
    target_iri: Optional[str] = None
    target_document: Optional[str] = None
    fields: Optional[dict[str, Literal["add", "replace", "reject"]]] = None
    note: str = ""

    @model_validator(mode="after")
    def _validate_operation_payload(self) -> Self:
        if self.operation == "merge":
            if not self.target_iri:
                raise ValueError("Merge decisions require target_iri.")
            if self.target_document is not None:
                raise ValueError("Only add decisions may contain target_document.")
        elif self.target_iri is not None or self.fields is not None:
            raise ValueError("Only merge decisions may contain target_iri or fields.")
        elif self.operation != "add" and self.target_document is not None:
            raise ValueError("Only add decisions may contain target_document.")
        return self


class OntologyMergeDecisionDebugRequest(OntologyMergeReviewRequest):
    decisions: list[OntologyMergeDecision] = Field(default_factory=list)


# only for naming clarity
class OntologyMergePrepareRequest(OntologyMergeDecisionDebugRequest):
    pass


class OntologyMergePublishRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    ontology_identity: OntologyVersionIdentity
    ontology_files: list[OntologyFileUpload] = Field(default_factory=list)
    annotation_labels: Optional[list[str]] = None
    ttl_content: Optional[str] = None
    changelog_entry: str
    commit_prefix: Optional[str] = None
    annotation_version: Optional[str] = None
    tbox: str
    abox: str

    @model_validator(mode="before") # normalize payload before normal validation happens
    @classmethod
    def _resolve_ontology_identity(cls, value: object) -> object:
        if not isinstance(value, dict):
            return value
        data = dict(value)
        identity = OntologyVersionIdentity.model_validate(data.get("ontology_identity"))
        if "branch" in data:
            legacy_branch = OntologyVersionIdentity(
                branch=data["branch"],
                version=identity.version,
            ).branch
            if legacy_branch != identity.branch:
                raise ValueError("branch conflicts with ontology_identity.branch.")
        data["branch"] = identity.branch
        data["ontology_identity"] = identity
        return data

    @field_validator("annotation_version", mode="before")
    @classmethod
    def _normalize_annotation_version(cls, value: object) -> str | None:
        if value is None:
            return None
        normalized = str(value).strip()
        return normalized or None


class OntologyAcceptRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    annotation_version: Optional[str] = None
    explanation: str
    tbox: str
    abox: str

    @field_validator("annotation_version", mode="before")
    @classmethod
    def _normalize_annotation_version(cls, value: object) -> str | None:
        if value is None:
            return None
        normalized = str(value).strip()
        return normalized or None


class OntologyRejectRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    delete_linked_annotations: bool | None = None
