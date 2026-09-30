"""Public annotation review, source and guideline responses."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SuccessResponse(BaseModel):
    success: bool


class SuccessMessageResponse(SuccessResponse):
    message: str


class AnnotationEntityView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    type: str
    value: str
    start: int | None = None
    end: int | None = None


class SubentryAnnotationEntityView(AnnotationEntityView):
    subentry_index: int | None = None


class AnnotationReviewData(BaseModel):
    regest_id: str
    version: str
    source_version: str | None = None
    header_entities: list[AnnotationEntityView]
    subentry_entities: list[SubentryAnnotationEntityView]
    omitted_entity_count: int
    generation_placeholder: bool
    has_entities: bool
    created_at: str | None


class AnnotationReviewResponse(SuccessResponse):
    data: AnnotationReviewData


class AnnotationVersion(BaseModel):
    version: str
    generation_placeholder: bool


class AnnotationCopySource(BaseModel):
    version: str
    created_at: str | None
    header_entity_count: int
    subentry_entity_count: int


class AnnotationVersionsData(BaseModel):
    regest_id: str
    versions: list[AnnotationVersion]


class AnnotationCopySourcesData(BaseModel):
    regest_id: str
    versions: list[AnnotationCopySource]


class AnnotationVersionsResponse(SuccessResponse):
    data: AnnotationVersionsData


class AnnotationCopySourcesResponse(SuccessResponse):
    data: AnnotationCopySourcesData


class GitHubFileSource(BaseModel):
    repo: str
    path: str
    ref: str
    ref_type: Literal["branch", "tag", "commit"]
    commit_sha: str | None = Field(default=None, exclude_if=lambda value: value is None)
    blob_sha: str | None = Field(default=None, exclude_if=lambda value: value is None)
    sha: str | None = Field(default=None, exclude_if=lambda value: value is None)


class AnnotationLabelsResponse(SuccessResponse):
    available: bool
    labels: list[str]
    source: GitHubFileSource
    content: str | None = Field(default=None, exclude_if=lambda value: value is None)
    version: str | None = Field(default=None, exclude_if=lambda value: value is None)


class GitHubReleaseTag(BaseModel):
    name: str
    scoped_name: str
    commit: str


class GitHubTagsResponse(SuccessResponse):
    tags: list[GitHubReleaseTag]


class AnnotationGuidelineResponse(SuccessResponse):
    content: str
    version: str
    commit_sha: str
    blob_sha: str
    changelog_entry: str
