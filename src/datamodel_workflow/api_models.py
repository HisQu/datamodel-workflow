from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator
from .ontology_contracts import OntologyGeneratedData
from .ontology_refs import OntologyVersionIdentity
from .settings import DEFAULT_ONTOLOGY_MODEL_NAME


def _coalesce_ontology_identity(
    value,
    *,
    branch_field: str,
    version_field: str,
    default_version: str | None = None,
):
    if not isinstance(value, dict):
        return value
    data = dict(value)
    nested = data.get("ontology_identity")
    if nested is None:
        if version_field not in data and default_version is None:
            return data
        identity = OntologyVersionIdentity(
            branch=data.get(branch_field, "main"),
            version=data.get(version_field, default_version),
        )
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


class OntologyContextIdentityRequest(BaseModel):
    ontology_identity: OntologyVersionIdentity
    branch: str = "main"
    ontology_version: str

    @model_validator(mode="before")
    @classmethod
    def _resolve_ontology_identity(cls, value):
        return _coalesce_ontology_identity(
            value,
            branch_field="branch",
            version_field="ontology_version",
        )


class RegestUpdate(BaseModel):
    header: Optional[dict] = None
    full_text: Optional[str] = None
    subentries: Optional[dict] = None
    ontology: Optional[dict] = None
    competency_questions: Optional[list] = None
    annotation_guideline_delta: Optional[dict] = None


class RegestMetadata(BaseModel):
    id: str
    type: str
    version: Optional[str] = None
    has_conflicts: bool = False
    annotation_count: int = 0
    latest_version: Optional[str] = None


class PaginatedResponse(BaseModel):
    items: list[RegestMetadata]
    total: int
    page: int
    page_size: int
    has_next: bool


class NERRequest(BaseModel):
    model: str
    guideline_version: str
    regest_ids: list[str]
    branch: str = "main"
    min_version: Optional[str] = None
    top_n: int = 5
    example_limit: int = 10


class NERResponse(BaseModel):
    success: bool
    message: str
    processed_count: int
    errors: list[str]
    session_id: str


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
    def _normalize_version(cls, value):
        normalized = str(value or "").strip()
        return normalized.removeprefix("v")


class AnnotationAcceptRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    header_entities: list[dict]
    subentry_entities: list[dict]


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
    def _resolve_ontology_identity(cls, value):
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
    def _resolve_ontology_identity(cls, value):
        return _coalesce_ontology_identity(
            value,
            branch_field="branch_slug",
            version_field="version",
            default_version="0.1.0",
        )

    @field_validator("version", mode="before")
    @classmethod
    def _normalize_initial_version(cls, value):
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
    def _normalize_regest_ids(cls, value):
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
    def _require_ids_for_subset(self):
        if not self.import_all and not self.regest_ids:
            raise ValueError("Provide regest_ids or set import_all to true.")
        return self


class OntologyLabelOptionsRequest(BaseModel):
    branch: str = "main"
    ontology_files: list[OntologyFileUpload]


class OntologyGenerateRequest(OntologyContextIdentityRequest):
    regest_id: str
    version: str
    annotation_version: Optional[str] = None
    user_input: str
    min_example_version: Optional[str] = "1.0.0"
    model_name: str = DEFAULT_ONTOLOGY_MODEL_NAME
    context_mode: Literal["rag", "full_ontology"] = "rag"
    use_only_existing_ontology_terms: Optional[bool] = False
    allow_text_interpretation: Optional[bool] = False
    include_annotations: bool = True

    @field_validator("annotation_version", mode="before")
    @classmethod
    def _normalize_annotation_version(cls, value):
        if value is None:
            return None
        if isinstance(value, str):
            normalized = value.strip()
            return normalized or None
        if isinstance(value, dict):
            nested = value.get("version")
            if nested is None:
                return None
            normalized = str(nested).strip()
            return normalized or None
        normalized = str(value).strip()
        return normalized or None

    @field_validator("include_annotations", mode="before")
    @classmethod
    def _normalize_include_annotations(cls, value):
        if value is None:
            return True
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on"}:
                return True
            if normalized in {"0", "false", "no", "off", ""}:
                return False
        return bool(value)


class OntologyPromptPreviewRequest(OntologyContextIdentityRequest):
    regest_id: str
    user_input: str
    min_example_version: Optional[str] = "1.0.0"
    model_name: str = DEFAULT_ONTOLOGY_MODEL_NAME
    context_mode: Literal["rag", "full_ontology"] = "rag"
    use_only_existing_ontology_terms: Optional[bool] = False
    allow_text_interpretation: Optional[bool] = False
    include_annotations: bool = True


class E2EAnnotationConfig(BaseModel):
    model: str
    guideline_version: str
    min_version: Optional[str] = None
    top_n: int = 5
    example_limit: int = 10


class E2EOntologyConfig(BaseModel):
    version: str
    ontology_version: str
    user_input: str
    min_example_version: Optional[str] = "1.0.0"
    model_name: str = DEFAULT_ONTOLOGY_MODEL_NAME
    context_mode: Literal["rag", "full_ontology"] = "rag"
    use_only_existing_ontology_terms: Optional[bool] = False
    allow_text_interpretation: Optional[bool] = False
    include_annotations: bool = True


class E2ERunRequest(BaseModel):
    regest_id: str
    branch: str = "main"
    annotation: E2EAnnotationConfig
    ontology: E2EOntologyConfig
    persist_debug_output: bool = True
    existing_data_policy: Literal["reuse", "recreate"] = "reuse"


class OntologyRegenerateRequest(BaseModel):
    regest_id: str
    version: str
    explanation: str
    tbox: str
    abox: str
    modified_explanation: str
    modified_tbox: str
    modified_abox: str
    regest_structured_data: dict
    user_input: str
    context_examples: list
    user_id: str
    thread_id: str


class OntologyReviewRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"


class OntologyReviewResponse(BaseModel):
    success: bool
    data: OntologyGeneratedData


# version: version of generated snippet/source
# target_ontology_version: version of the target to merge into
# they should always be identical but i am not sure if we already disabled the
# selection of the target ontology in the UI
# TODO: only let the user interfere with the current version of annoations and ontology
# and let the older versions only be available to read for context but not editable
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
    def _validate_operation_payload(self):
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
    def _resolve_ontology_identity(cls, value):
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
    def _normalize_annotation_version(cls, value):
        if value is None:
            return None
        normalized = str(value).strip()
        return normalized or None


class OntologyTboxDiffRequest(BaseModel):
    regest_id: str
    version: str
    ontology_version: Optional[str] = None
    tbox: Optional[str] = None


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
    def _normalize_annotation_version(cls, value):
        if value is None:
            return None
        normalized = str(value).strip()
        return normalized or None


class OntologyRejectRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    delete_linked_annotations: bool | None = None


class OntologyMergeRequest(BaseModel):
    tbox: str
    ontology_version: str


class OntologyPublishToGitRequest(BaseModel):
    merged_ttl: str
    new_version: str
    changelog_entry: str
    version_type: str


class OntologyUpdateDBRequest(BaseModel):
    regest_id: str
    old_version: str
    new_version: str
    annotation_version: str
    explanation: str
    tbox: str
    abox: str
