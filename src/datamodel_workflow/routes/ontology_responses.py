"""Explicit public payloads for historical ontology viewing, review and release."""

from typing import Literal

from pydantic import BaseModel, Field

from ..branch_storage import OntologyBranchInDB
from ..ontology_contracts import OntologyPrompts, OntologyPromptTokenReport
from .annotation_responses import GitHubFileSource, SuccessResponse


OntologyEntityType = Literal[
    "classes", "objectProperties", "dataProperties", "annotationProperties"
]


class LocalizedOntologyText(BaseModel):
    value: str
    language: str | None = Field(default=None, exclude_if=lambda value: value is None)


class OntologyViewerEntity(BaseModel):
    iri: str
    type: OntologyEntityType
    label: list[LocalizedOntologyText]
    definition: list[LocalizedOntologyText]
    parents: list[str]
    children: list[str]
    domain: list[str]
    range: list[str]


class OntologyViewerSource(BaseModel):
    branch: str
    version: str
    ttlSha256: str
    classification: Literal["explicit_normalized"]
    warnings: list[str]


class OntologyViewerEntities(BaseModel):
    classes: list[OntologyViewerEntity]
    objectProperties: list[OntologyViewerEntity]
    dataProperties: list[OntologyViewerEntity]
    annotationProperties: list[OntologyViewerEntity]


class OntologyViewerModel(BaseModel):
    source: OntologyViewerSource
    entitiesByType: OntologyViewerEntities


class OntologyBranchesResponse(SuccessResponse):
    branches: list[OntologyBranchInDB]


class AnnotationLabelOption(BaseModel):
    id: str
    label: str
    iri: str


class OntologyLabelOptionsResponse(SuccessResponse):
    branch: str
    options: list[AnnotationLabelOption]
    selected_labels: list[str]
    source: GitHubFileSource


class OntologyFilePaths(BaseModel):
    raw: str
    processed: str


class OntologyPublicationResponse(SuccessResponse):
    version: str
    tag: str
    commit: str
    annotation_labels: list[str]
    files: dict[str, OntologyFilePaths | str]
    message: str


class OntologyBranchCreatedResponse(OntologyPublicationResponse):
    branch: OntologyBranchInDB


class OntologyMergePublishedResponse(OntologyPublicationResponse):
    ontology_id: str
    snippet_persisted: bool
    abox_persisted: bool


class OntologyBranchImportResponse(SuccessResponse):
    source_branch: str
    target_branch: str
    target_version: str
    requested_count: int
    imported_count: int
    skipped_existing_count: int
    missing_count: int
    failed_count: int
    imported_regest_ids: list[str]
    skipped_existing_regest_ids: list[str]
    missing_regest_ids: list[str]
    failed_regest_ids: list[str]
    errors: list[str]


class MergeRdfTerm(BaseModel):
    kind: Literal["literal", "iri", "blank_node", "unknown"]
    value: str
    language: str | None = None
    datatype_iri: str | None = None


class MergeRdfTriple(BaseModel):
    subject: MergeRdfTerm
    predicate: MergeRdfTerm
    object: MergeRdfTerm


class MergePlainTriple(BaseModel):
    subject: str
    predicate: str
    object: str


class MergeField(BaseModel):
    predicate_iri: str
    predicate_label: str
    action: Literal["add", "replace", "reject"]
    configured: bool
    source_value_count: int


class MergeEntity(BaseModel):
    iri: str
    label: str
    entity_type: str
    labels: list[str]
    alt_labels: list[str]
    definitions: list[str]
    superclasses: list[str]
    subproperties: list[str]
    domains: list[str]
    ranges: list[str]
    merge_fields: list[MergeField]
    triples: list[MergeRdfTriple]
    turtle: str


class MergeSimilarity(BaseModel):
    total: float
    lexical: float
    synonym: float
    structural: float | None
    explanation: str


class MergeSuggestion(BaseModel):
    operation: Literal["add", "merge", "reject", "review"]
    target_iri: str | None
    confidence: MergeSimilarity
    rationale: str


class MergeCandidate(BaseModel):
    entity: MergeEntity
    confidence: MergeSimilarity
    same_fields: list[str]
    different_fields: list[str]


class MergeReviewRow(BaseModel):
    source: MergeEntity
    suggestion: MergeSuggestion
    candidates: list[MergeCandidate]


class MergeTargetDocument(BaseModel):
    id: str
    label: str
    filename: str


class OntologyMergeReviewData(BaseModel):
    regest_id: str
    version: str
    target_ontology_version: str
    target_documents: list[MergeTargetDocument]
    explanation: str
    prompts: OntologyPrompts
    promptTokenReport: OntologyPromptTokenReport
    snippet_viewer_model: OntologyViewerModel
    tbox: str
    abox: str
    rows: list[MergeReviewRow]
    review_entity_count: int
    broad_snippet_entity_count: int


class OntologyMergeReviewResponse(SuccessResponse):
    data: OntologyMergeReviewData


class MergeDecision(BaseModel):
    operation: Literal["add", "merge", "reject"]
    source_iri: str
    target_iri: str | None = None
    target_document: str | None = None
    fields: dict[str, Literal["add", "replace", "reject"]] | None = None
    note: str | None = None


class OntologyMergeDebugResponse(SuccessResponse):
    debug_path: str
    decisions: list[MergeDecision]


class MergePatch(BaseModel):
    applied_decision_count: int
    entity_mappings: dict[str, str]
    added_entities: list[str]
    rejected_entities: list[str]
    staged_additions_count: int
    staged_removals_count: int
    staged_additions: list[MergePlainTriple]
    staged_removals: list[MergePlainTriple]
    staged_additions_by_document: dict[str, list[MergePlainTriple]]
    staged_removals_by_document: dict[str, list[MergePlainTriple]]


class MergeConflict(BaseModel):
    conflict_id: str
    kind: str
    blocking: bool
    message: str
    unresolved_iri: str | None
    affected_triples: list[MergePlainTriple]
    resolution_options: list[str]


class OntologyMergeConflictsResponse(SuccessResponse):
    status: Literal["conflicts"]
    can_apply: bool
    patch: MergePatch
    conflicts: list[MergeConflict]


class OntologyMergeAppliedResponse(SuccessResponse):
    status: Literal["applied"]
    can_apply: bool
    patch: MergePatch
    conflicts: list[MergeConflict]
    decisions_path: str
    merged_ontology_path: str
    merged_ontology_ttl: str
    merged_ontology_files: dict[str, str]
    additions_applied: int
    removals_applied: int
    abox_dropped_triples: int
    abox_dropped_subjects: list[str]
    abox_transform_skipped: bool
    edited_snippet_tbox: str
    edited_snippet_abox: str
