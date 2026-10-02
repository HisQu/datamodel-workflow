"""Public record presentations, metadata pages and explicit document exports."""

from typing import Literal

from pydantic import BaseModel, Field, JsonValue

from .annotation_responses import (
    AnnotationEntityView,
    SubentryAnnotationEntityView,
    SuccessResponse,
)


class RegestTextSegment(BaseModel):
    text: str
    entities: list[AnnotationEntityView]


class AnnotationGuidelineDelta(BaseModel):
    version: str
    changes_summary: str


class RegestOntology(BaseModel):
    explanation: str
    tbox: str
    abox: str
    version: str
    generation_placeholder: bool


class RegestData(BaseModel):
    full_text: str
    header: RegestTextSegment
    subentries: dict[int, RegestTextSegment]
    generation_placeholder: bool | None = None
    annotation_guideline_delta: AnnotationGuidelineDelta | None = None
    ontology: RegestOntology | None = None


class RegestResponse(SuccessResponse):
    type: Literal["raw", "annotated", "ontology"]
    data: RegestData


class RandomRegestResponse(RegestResponse):
    id: str
    ordinal_index: int
    total_regests: int
    seed: int


class LinkedAnnotationVersion(BaseModel):
    version: str
    created_at: str | None = None


class RegestMetadataItem(BaseModel):
    id: str
    type: Literal["raw", "annotated", "ontology"]
    version: str | None
    generation_placeholder: bool | None = None
    linked_annotations: list[LinkedAnnotationVersion] | None = None


class RegestsMetadataResponse(BaseModel):
    items: list[RegestMetadataItem]
    total: int
    page: int
    page_size: int
    has_next: bool


class RegestNeighborsResponse(SuccessResponse):
    id: str
    previous_id: str | None
    next_id: str | None


class RegestDocumentIdentity(BaseModel):
    mongo_id: str | None = Field(default=None, alias="_id")
    created_at: str | None = None


class RawRegestDocument(RegestDocumentIdentity):
    id: str
    header: str | None = None
    subentries: list[str] | None = None
    resolved_header: str | None = None
    resolved_subentries: list[str] | None = None


class AnnotationOntologyLink(BaseModel):
    ontology_collection_id: str


class OntologyAnnotationLink(BaseModel):
    annotations_collection_id: str


class GenerationDependency(BaseModel):
    ner_commit: str | None = None
    opa_commit: str | None = None


class AnnotationRegestDocument(RegestDocumentIdentity):
    regest_id: str
    version: str
    header_entities: list[AnnotationEntityView] | None = None
    subentry_entities: list[SubentryAnnotationEntityView] | None = None
    ontology: AnnotationOntologyLink | None = None
    dependency: GenerationDependency | None = None
    annotator_id: str | None = None
    competency_questions: list[str] | None = None
    type: str | None = None
    value: str | None = None


class OntologyRegestDocument(RegestDocumentIdentity):
    regest_id: str
    version: str
    ontology_name: str | None = None
    explanation: str | None = None
    tbox: str | dict[str, JsonValue] | None = None
    abox: str | dict[str, JsonValue] | None = None
    creator_id: str | None = None
    annotations: list[OntologyAnnotationLink] | None = None
    dependency: GenerationDependency | None = None
    type: str | None = None
    value: str | None = None


class RegestExportItem(BaseModel):
    regest_id: str
    raw: RawRegestDocument | None
    annotations: list[AnnotationRegestDocument]
    ontologies: list[OntologyRegestDocument]


class RegestsExportResponse(SuccessResponse):
    requested_count: int
    found_count: int
    missing_regest_ids: list[str]
    items: list[RegestExportItem]
