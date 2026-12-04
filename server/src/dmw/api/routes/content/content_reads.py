"""DMW's one corpus search (content.md D-16) over a project's corpora, and the
installation's search engine. Searches need `read_project` in the project they read.
The Workflow and step listings are in `project_content/process_contracts.py`.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final, Literal, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.attached_bodies import (
    AttachedChoicesBody,
    AttachedFilterFields,
    AttachedFormBody,
    attached_forms,
)
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.api.search_snippets import SearchSnippetBody
from dmw.content.public.corpus import (
    CorpusSearchResult,
    SearchEngineDescription,
    SearchScoring,
    SearchTarget,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.refs import CollectionVersionRef

DEFAULT_SEARCH_RESULTS: Final = 20

content_reads_router = APIRouter(tags=["project content"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CorpusSearchQuery(AttachedFilterFields):
    query: str = Field(
        min_length=1,
        description='Words, all required; a bare word matches the words it starts; `"…"` a '
        "phrase of whole words within one segment; `OR` between alternatives; `word~1` or "
        "`word~2` fuzzy, where the engine has it. Search-field commands add to the request's "
        "settings: `/type:raw|annotated|ontology`, `/scoring:constant|Bm_25`, "
        "`/search_ontology`, `/header_label:[key,key=value]`, `/subentry_label:[…]`; "
        "`/clear` searches nothing and answers `cleared`. Labels named need no words.",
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
    unit: str | None = Field(
        default=None,
        description="A kind of segment that repeats (a corpus's `unit_types`): each hit is one "
        "such segment, matched with the segment that leads it as context, instead of the whole "
        "document. Not with `segment_type`, `statements` or labels alone.",
    )
    offset: int = Field(default=0, ge=0, description="How many hits to skip: the page's start.")
    search_in: Literal["text", "statements"] = Field(
        default="text",
        description="Where the words are matched: the documents' `text`, or the `statements` "
        "attached to them (what their extraction results say); `segment_type` is for the text.",
    )
    scoring: Literal["bm25", "constant"] | None = Field(
        default=None,
        description="How matching text is scored: `bm25` (the default), or `constant`, where "
        "each matching term counts 1 and equal scores keep the engine's order.",
    )
    limit: int = Field(default=DEFAULT_SEARCH_RESULTS, ge=1)


class CorpusSearchHitBody(_Body):
    corpus_version: str
    document: str
    segment: str | None
    document_key: str
    short_key: str | None = Field(
        description="The key as the corpus version's first key form writes it short, such as "
        "`3/58` for `10300058` (`key_forms`); null if no form writes it."
    )
    unit: str | None = Field(
        description="The hit's own segment where a hit is one: what it opens and a Run started "
        "from it works on. A unit searched for (`unit`), or the part the query cites in one of "
        "the corpus's citation forms (`citation_forms`), such as `3/58/1`. Null for a whole "
        "document."
    )
    snippet: SearchSnippetBody
    context: SearchSnippetBody | None = Field(
        description="A unit hit's context: the segment that leads it, around its match."
    )
    context_segment: str | None = Field(
        description="The segment `context` is from, which a Run started on the unit reads with it."
    )
    score: float
    attached: list[AttachedFormBody] = Field(
        description="Data attached to the document, the most developed first; empty if raw."
    )
    by_key: bool = Field(
        description="The query is this document's key, in full or in a short form its corpus "
        "declares (`key_forms`); such hits come first."
    )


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
    cleared: bool = Field(
        default=False,
        description="The query was `/clear`: clear the search settings; nothing was searched.",
    )
    total: int = Field(
        default=0, description="How many hits match in all, beyond this page (v1's total)."
    )
    next_offset: int | None = Field(
        default=None,
        description="The `offset` of the next page; null when no more can be listed: every "
        "hit is, or the next lies beyond `content.maximum_listed_items`.",
    )
    index: Literal["ready", "preparing"] = Field(
        default="ready",
        description="`preparing`: a corpus version's search index is still being prepared in "
        "the background, so the words were not searched; key matches are listed. Ask again "
        "shortly.",
    )

    @classmethod
    def of(cls, result: CorpusSearchResult, engine: SearchEngineDescription) -> Self:
        return cls(
            corpus_versions=[str(version) for version in result.corpus_versions],
            engine=SearchEngineBody.of(engine),
            cleared=result.cleared,
            total=result.total,
            next_offset=result.next_offset,
            index=result.index.value,
            hits=[
                CorpusSearchHitBody(
                    corpus_version=str(hit.corpus_version),
                    document=str(hit.document),
                    segment=str(hit.segment) if hit.segment is not None else None,
                    document_key=hit.document_key,
                    short_key=hit.short_key,
                    unit=str(hit.unit) if hit.unit is not None else None,
                    snippet=SearchSnippetBody.of(hit.snippet),
                    context=None if hit.context is None else SearchSnippetBody.of(hit.context),
                    context_segment=(
                        None if hit.context_segment is None else str(hit.context_segment)
                    ),
                    score=hit.score,
                    attached=attached_forms(result.attachments.get(hit.document.item_id)),
                    by_key=hit.by_key,
                )
                for hit in result.hits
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
        versions,
        search.query,
        segment_type=search.segment_type,
        limit=search.limit,
        offset=search.offset,
        unit_type=search.unit,
        attached=search.attached_filter(),
        target=SearchTarget(search.search_in),
        scoring=None if search.scoring is None else SearchScoring(search.scoring),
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
    "/projects/{project_id}/attached-data",
    summary="What the attached-data filters can name in the project, with document counts",
    responses=CONTENT_READ_RESPONSES,
)
async def read_attached_choices(project_id: str, caller: Caller) -> AttachedChoicesBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    return AttachedChoicesBody.of(await caller.content.document_attachments.choices(project))
