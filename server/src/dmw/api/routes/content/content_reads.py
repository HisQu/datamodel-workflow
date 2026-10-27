"""Searches and listings over exact versions: full-text search of a corpus version and
the Workflow library of a model version. Both need `read_project` in the project they
read.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.content.public.corpus import CorpusSearchResult
from dmw.content.public.services import WorkflowListing
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

DEFAULT_SEARCH_RESULTS: Final = 20

content_reads_router = APIRouter(tags=["project content"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CorpusSearchQuery(_Body):
    query: str = Field(min_length=1, description="Words; all must occur.")
    version: str | None = Field(
        default=None, description="Commit ID of the corpus version; the latest if none."
    )
    segment_type: str | None = Field(default=None, description="Only segments of this type.")
    limit: int = Field(default=DEFAULT_SEARCH_RESULTS, ge=1)


class CorpusSearchHitBody(_Body):
    document: str
    segment: str | None
    document_key: str
    snippet: str
    score: float


class CorpusSearchResultBody(_Body):
    corpus_version: str
    hits: list[CorpusSearchHitBody]

    @classmethod
    def of(cls, result: CorpusSearchResult) -> Self:
        return cls(
            corpus_version=str(result.corpus_version),
            hits=[
                CorpusSearchHitBody(
                    document=str(hit.document),
                    segment=str(hit.segment) if hit.segment is not None else None,
                    document_key=hit.document_key,
                    snippet=hit.snippet,
                    score=hit.score,
                )
                for hit in result.hits
            ],
        )


class WorkflowListingEntryBody(_Body):
    reference: str
    name: str
    description: str
    step_count: int
    reads_source_version: bool = Field(
        description="A step reads the Thread's bound source version: the Workflow can "
        "update a corpus from a hosted source."
    )
    runs_in_project: bool = Field(
        description="The project runs it: one of its own, or a library Workflow its bindings "
        "name. Pickers offer these first."
    )


class WorkflowListingBody(_Body):
    version: str
    workflows: list[WorkflowListingEntryBody]

    @classmethod
    def of(cls, listing: WorkflowListing) -> Self:
        return cls(
            version=str(listing.version),
            workflows=[
                WorkflowListingEntryBody(
                    reference=str(entry.reference),
                    name=entry.name,
                    description=entry.description,
                    step_count=entry.step_count,
                    reads_source_version=entry.reads_source_version,
                    runs_in_project=entry.runs_in_project,
                )
                for entry in listing.workflows
            ],
        )


@content_reads_router.get(
    "/corpora/{corpus_id}/search",
    summary="Segments of a corpus version (the latest if none is named) holding every word",
    responses=CONTENT_READ_RESPONSES,
)
async def search_corpus(
    corpus_id: str, search: Annotated[CorpusSearchQuery, Query()], caller: Caller
) -> CorpusSearchResultBody:
    corpora = caller.content.corpora
    corpus = await corpora.corpus(CollectionId.parse(corpus_id))
    await caller.require(Action.READ_PROJECT, corpus.project_id)
    corpus_version = (
        await corpora.latest_version(corpus.collection_id)
        if search.version is None
        else CollectionVersionRef(
            collection_id=corpus.collection_id, commit=GitObjectId.parse(search.version)
        )
    )
    result = await corpora.search_documents(
        corpus_version, search.query, segment_type=search.segment_type, limit=search.limit
    )
    return CorpusSearchResultBody.of(result)


@content_reads_router.get(
    "/projects/{project_id}/content/workflows",
    summary="The Workflows of a model version (the latest if none is named): the library",
    responses=CONTENT_READ_RESPONSES,
)
async def list_workflows(
    project_id: str,
    caller: Caller,
    version: Annotated[str | None, Query(description="Commit ID of the model version.")] = None,
    query: Annotated[str | None, Query(description="Text in the name or description.")] = None,
) -> WorkflowListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.process_items.list_workflows(model_version, text_filter=query)
    return WorkflowListingBody.of(listing)
