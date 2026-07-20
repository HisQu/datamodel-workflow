from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator
from .ontology_contracts import OntologyGeneratedData
from .settings import DEFAULT_ONTOLOGY_MODEL_NAME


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


class OntologyUploadRequest(BaseModel):
    ttl_content: str
    version: str
    changelog_entry: str
    branch: str = "main"
    commit_prefix: Optional[str] = None


class OntologyBranchCreateRequest(BaseModel):
    branch_slug: str
    branch_name: Optional[str] = None
    version: str = "0.1.0"
    ttl_content: str
    changelog_entry: str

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


class OntologyGenerateRequest(BaseModel):
    regest_id: str
    version: str
    branch: str = "main"
    annotation_version: Optional[str] = None
    ontology_version: str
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


class OntologyPromptPreviewRequest(BaseModel):
    regest_id: str
    branch: str = "main"
    ontology_version: str
    user_input: str
    min_example_version: Optional[str] = "1.0.0"
    model_name: str = DEFAULT_ONTOLOGY_MODEL_NAME
    context_mode: Literal["rag", "full_ontology"] = "full_ontology"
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
    fields: Optional[dict[str, Literal["add", "replace", "reject"]]] = None
    note: str = ""

    @model_validator(mode="after")
    def _validate_operation_payload(self):
        if self.operation == "merge":
            if not self.target_iri:
                raise ValueError("Merge decisions require target_iri.")
        elif self.target_iri is not None or self.fields is not None:
            raise ValueError("Only merge decisions may contain target_iri or fields.")
        return self


class OntologyMergeDecisionDebugRequest(OntologyMergeReviewRequest):
    decisions: list[OntologyMergeDecision] = Field(default_factory=list)


class OntologyMergeApplyRequest(OntologyMergeDecisionDebugRequest):
    annotation_version: Optional[str] = None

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
