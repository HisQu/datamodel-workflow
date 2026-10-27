"""Searches and listings over exact versions: DMW's one corpus search (content.md D-16)
over a project's corpora, and the Workflow library of a model version. Both need
`read_project` in the project they read.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.content.public.corpus import CorpusSearchResult, SearchEngineDescription
from dmw.content.public.services import WorkflowListing
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.refs import CollectionVersionRef

DEFAULT_SEARCH_RESULTS: Final = 20

content_reads_router = APIRouter(tags=["project content"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CorpusSearchQuery(_Body):
    query: str = Field(
        min_length=1,
        description='Words, all required; `"…"` a phrase within one segment; `OR` between '
        "alternatives; `word~1` or `word~2` fuzzy, where the engine has it.",
    )
    corpus: list[str] = Field(
        default_factory=list,
        description="Corpus IDs to search at their latest versions; all of the project's "
        "corpora if neither this nor `version` names one.",
    )
    version: list[str] = Field(
        default_factory=list, description="Exact corpus versions (`<corpus>@<commit>`) to search."
    )
    segment_type: str | None = Field(default=None, description="Only segments of this type.")
    limit: int = Field(default=DEFAULT_SEARCH_RESULTS, ge=1)


class CorpusSearchHitBody(_Body):
    corpus_version: str
    document: str
    segment: str | None
    document_key: str
    snippet: str
    score: float


class SearchEngineBody(_Body):
    engine: str = Field(description="`mongodb_search`, or `sqlite_fts5` in light mode.")
    features: list[str] = Field(description="What queries may use beyond words, phrases, AND, OR.")

    @classmethod
    def of(cls, description: SearchEngineDescription) -> Self:
        return cls(
            engine=description.engine.value,
            features=sorted(feature.value for feature in description.features),
        )


class CorpusSearchResultBody(_Body):
    corpus_versions: list[str]
    engine: SearchEngineBody
    hits: list[CorpusSearchHitBody]

    @classmethod
    def of(cls, result: CorpusSearchResult, engine: SearchEngineDescription) -> Self:
        return cls(
            corpus_versions=[str(version) for version in result.corpus_versions],
            engine=SearchEngineBody.of(engine),
            hits=[
                CorpusSearchHitBody(
                    corpus_version=str(hit.corpus_version),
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
    "/projects/{project_id}/search",
    summary="DMW's one search over the project's corpora, or the ones named",
    responses=CONTENT_READ_RESPONSES,
)
async def search_corpora(
    project_id: str, search: Annotated[CorpusSearchQuery, Query()], caller: Caller
) -> CorpusSearchResultBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    search_service = caller.content.corpus_search
    versions = await _searched_versions(caller, project, search)
    if not versions:  # a project without corpora finds nothing
        return CorpusSearchResultBody(
            corpus_versions=[], engine=SearchEngineBody.of(search_service.engine), hits=[]
        )
    result = await search_service.search(
        versions, search.query, segment_type=search.segment_type, limit=search.limit
    )
    return CorpusSearchResultBody.of(result, search_service.engine)


async def _searched_versions(
    caller: Caller, project: ProjectId, search: CorpusSearchQuery
) -> list[CollectionVersionRef]:
    """The versions the query names, or every corpus's latest; all of them the project's."""
    corpora = caller.content.corpora
    corpus_ids = [CollectionId.parse(corpus_id) for corpus_id in search.corpus]
    named = [CollectionVersionRef.parse(version) for version in search.version]
    if not named and not corpus_ids:
        corpus_ids = [record.collection_id for record in await corpora.list_corpora(project)]
    named += [await corpora.latest_version(corpus_id) for corpus_id in corpus_ids]
    for version in named:
        if (await corpora.corpus(version.collection_id)).project_id != project:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project has no corpus with this ID.",
                details={"resource_kind": "corpus", "collection_id": str(version.collection_id)},
            )
    return named


@content_reads_router.get(
    "/content/search-engine",
    summary="The installation's search engine, and what its queries may use",
    responses=CONTENT_READ_RESPONSES,
)
async def read_search_engine(caller: Caller) -> SearchEngineBody:
    return SearchEngineBody.of(caller.content.corpus_search.engine)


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
