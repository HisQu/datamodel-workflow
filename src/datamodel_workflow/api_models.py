from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel
from .ontology_contracts import OntologyGeneratedData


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


class AnnotationAcceptRequest(BaseModel):
    regest_id: str
    version: str
    header_entities: list[dict]
    subentry_entities: list[dict]


class AnnotationRejectRequest(BaseModel):
    regest_id: str
    version: str


class OntologyUploadRequest(BaseModel):
    ttl_content: str
    version: str
    changelog_entry: str
    commit_prefix: Optional[str] = None


class OntologyGenerateRequest(BaseModel):
    regest_id: str
    version: str
    annotation_version: str
    ontology_version: str
    user_input: str
    min_example_version: Optional[str] = "1.0.0"
    model_name: str = "gpt5-mini"
    context_mode: Literal["rag", "full_ontology"] = "rag"
    use_only_existing_ontology_terms: Optional[bool] = False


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
    model_name: str = "gpt5-mini"
    context_mode: Literal["rag", "full_ontology"] = "rag"
    use_only_existing_ontology_terms: Optional[bool] = False


class E2ERunRequest(BaseModel):
    regest_id: str
    annotation: E2EAnnotationConfig
    ontology: E2EOntologyConfig
    persist_debug_output: bool = True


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


class OntologyReviewResponse(BaseModel):
    success: bool
    data: OntologyGeneratedData


class OntologyTboxDiffRequest(BaseModel):
    regest_id: str
    version: str
    ontology_version: Optional[str] = None
    tbox: Optional[str] = None


class OntologyAcceptRequest(BaseModel):
    regest_id: str
    version: str
    annotation_version: str
    explanation: str
    tbox: str
    abox: str


class OntologyRejectRequest(BaseModel):
    regest_id: str
    version: str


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
