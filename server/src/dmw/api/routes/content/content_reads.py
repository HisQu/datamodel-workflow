"""Full-text search of a corpus version. It needs `read_project` in the project it reads.
The Workflow and step listings are in `project_content/process_contracts.py`.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.content.public.corpus import CorpusSearchResult
from dmw.kernel.ids import CollectionId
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
