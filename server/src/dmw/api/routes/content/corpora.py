"""Corpora: create, import, list versions and documents.

Creating and a corpus's first import need `propose_change` in its project; importing
into a corpus that holds documents needs a curator of the corpus (Q-30). Reading needs
`read_project`. No `from __future__ import annotations`: FastAPI reads route annotations
at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.request_body import bounded_body
from dmw.api.routes.content.bodies import (
    CorpusBody,
    CorpusCreationBody,
    CorpusImportBody,
    CorpusImportResultBody,
    CorpusVersionBody,
    DocumentListingBody,
    JsonLinesImportQuery,
)
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.content.public.corpus import CorpusImportRequest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

JSON_LINES_MEDIA_TYPE: Final = "application/x-ndjson"
DEFAULT_PAGE_SIZE: Final = 50

corpora_router = APIRouter(tags=["corpora"])

PageOffset = Annotated[int, Query(ge=0)]
PageSize = Annotated[int, Query(ge=1, description="At most content.maximum_listed_items.")]


class EntryListingQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=DEFAULT_PAGE_SIZE, ge=1)
    query: str | None = None


@corpora_router.post(
    "/projects/{project_id}/corpora",
    summary="Create a corpus with its segmentation; its first version holds no documents",
    status_code=HTTPStatus.CREATED,
    responses=CONTENT_WRITE_RESPONSES,
)
async def create_corpus(project_id: str, body: CorpusCreationBody, caller: Caller) -> CorpusBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    overview = await caller.content.corpora.create_corpus(
        project_id=project,
        name=body.name,
        segmentation=body.segmentation,
        actor=caller.principal.user_id,
    )
    return CorpusBody.of(overview)


@corpora_router.get(
    "/projects/{project_id}/corpora",
    summary="The project's corpora, oldest first",
    responses=CONTENT_READ_RESPONSES,
)
async def list_corpora(project_id: str, caller: Caller) -> list[CorpusBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    corpora = caller.content.corpora
    return [
        CorpusBody.of(await corpora.corpus_overview(record.collection_id))
        for record in await corpora.list_corpora(project)
    ]


@corpora_router.get(
    "/corpora/{corpus_id}",
    summary="A corpus and its latest version",
    responses=CONTENT_READ_RESPONSES,
)
async def read_corpus(corpus_id: str, caller: Caller) -> CorpusBody:
    corpus = await _permitted_corpus(corpus_id, caller, Action.READ_PROJECT)
    return CorpusBody.of(await caller.content.corpora.corpus_overview(corpus))


@corpora_router.post(
    "/corpora/{corpus_id}/imports",
    summary="Import documents as one new corpus version (none if nothing changed)",
    responses=CONTENT_WRITE_RESPONSES,
)
async def import_documents(
    corpus_id: str, body: CorpusImportBody, caller: Caller
) -> CorpusImportResultBody:
    corpus = await _permitted_import(corpus_id, caller)
    result = await caller.content.corpora.import_documents(
        corpus_id=corpus,
        request=CorpusImportRequest(
            records=tuple(body.documents), mode=body.mode, segmentation=body.segmentation
        ),
        expected_version=_optional_commit(body.expected_version),
        actor=caller.principal.user_id,
    )
    return CorpusImportResultBody.of(result)


@corpora_router.post(
    "/corpora/{corpus_id}/imports/json-lines",
    summary="Import a JSON Lines file of documents (one {key, text, metadata} per line), "
    "optionally with a new segmentation, as one new corpus version",
    responses=CONTENT_WRITE_RESPONSES,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {JSON_LINES_MEDIA_TYPE: {"schema": {"type": "string"}}},
        }
    },
)
async def import_json_lines(
    corpus_id: str,
    query: Annotated[JsonLinesImportQuery, Query()],
    request: Request,
    caller: Caller,
) -> CorpusImportResultBody:
    corpus = await _permitted_import(corpus_id, caller)
    corpora = caller.content.corpora
    body = await _bounded_body(request, corpora.maximum_import_bytes)
    result = await corpora.import_documents(
        corpus_id=corpus,
        request=CorpusImportRequest(
            records=corpora.parse_json_lines_import(body),
            mode=query.mode,
            segmentation=query.segmentation,
        ),
        expected_version=_optional_commit(query.expected_version),
        actor=caller.principal.user_id,
    )
    return CorpusImportResultBody.of(result)


@corpora_router.get(
    "/corpora/{corpus_id}/versions",
    summary="The corpus's versions, newest first",
    responses=CONTENT_READ_RESPONSES,
)
async def list_versions(
    corpus_id: str, caller: Caller, limit: PageSize = DEFAULT_PAGE_SIZE
) -> list[CorpusVersionBody]:
    corpus = await _permitted_corpus(corpus_id, caller, Action.READ_PROJECT)
    versions = await caller.content.collection_versions.list_versions(corpus, limit=limit)
    return [CorpusVersionBody.of(version) for version in versions]


@corpora_router.get(
    "/corpora/{corpus_id}/versions/{commit}/documents",
    summary="One page of the documents in a corpus version, in creation order",
    responses=CONTENT_READ_RESPONSES,
)
async def list_documents(
    corpus_id: str,
    commit: str,
    caller: Caller,
    search: Annotated[EntryListingQuery, Query()],
) -> DocumentListingBody:
    corpus = await _permitted_corpus(corpus_id, caller, Action.READ_PROJECT)
    version = await caller.content.collection_versions.resolve_version(
        corpus, GitObjectId.parse(commit)
    )
    reference = CollectionVersionRef(collection_id=corpus, commit=version.reference.commit)
    if search.query is not None and search.query.strip():
        listing = await caller.content.corpora.search_entries(
            reference, search.query, offset=search.offset, limit=search.limit
        )
    else:
        listing = await caller.content.corpora.list_documents(
            reference, offset=search.offset, limit=search.limit
        )
    return DocumentListingBody.of(listing)


async def _permitted_corpus(corpus_id: str, caller: ContentCaller, action: Action) -> CollectionId:
    corpus = CollectionId.parse(corpus_id)
    record = await caller.content.corpora.corpus(corpus)
    await caller.require(action, record.project_id)
    return corpus


async def _permitted_import(corpus_id: str, caller: ContentCaller) -> CollectionId:
    """A first import needs `propose_change`; once the corpus holds documents, importing
    directly replaces what annotations and data read, so it needs a curator of the corpus
    (Q-30, security review M-4). Others propose a corpus change set instead."""
    corpus = await _permitted_corpus(corpus_id, caller, Action.PROPOSE_CHANGE)
    corpora = caller.content.corpora
    latest = await corpora.latest_version(corpus)
    if (await corpora.list_documents(latest, offset=0, limit=1)).total_document_count > 0:
        record = await corpora.corpus(corpus)
        await caller.require_corpus_curation(record.project_id, corpus)
    return corpus


def _optional_commit(text: str | None) -> GitObjectId | None:
    return GitObjectId.parse(text) if text is not None else None


async def _bounded_body(request: Request, maximum_bytes: int) -> bytes:
    """The request body, read only up to the limit, so an oversized import costs no memory."""
    body = await bounded_body(request, maximum_bytes)
    if body is None:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"The import exceeds the limit content.maximum_import_bytes = {maximum_bytes}.",
            details={"setting": "content.maximum_import_bytes", "limit": maximum_bytes},
        )
    return body
