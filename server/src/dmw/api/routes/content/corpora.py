"""Corpora: create, import, list versions and documents.

Creating and a corpus's first import need `propose_change` in its project; importing
into a corpus that holds documents needs a curator of the corpus (Q-30), and anyone else
with `propose_change` proposes that import for its curators to decide. Reading needs
`read_project`. No `from __future__ import annotations`: FastAPI reads route annotations
at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query, Request
from pydantic import Field

from dmw.accounts import Action
from dmw.api.request_body import bounded_import_body
from dmw.api.routes.content.attached_bodies import AttachedFilterFields
from dmw.api.routes.content.bodies import (
    CorpusBody,
    CorpusCreationBody,
    CorpusImportBody,
    CorpusImportProposalBody,
    CorpusImportResultBody,
    CorpusImportRoute,
    CorpusImportRouteBody,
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
from dmw.content.public.corpus import CorpusImportRequest, EntryOrder
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

JSON_LINES_MEDIA_TYPE: Final = "application/x-ndjson"
DEFAULT_PAGE_SIZE: Final = 50

corpora_router = APIRouter(tags=["corpora"])

PageOffset = Annotated[int, Query(ge=0)]
PageSize = Annotated[int, Query(ge=1, description="At most content.maximum_listed_items.")]


class EntryListingQuery(AttachedFilterFields):
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=DEFAULT_PAGE_SIZE, ge=1)
    query: str | None = Field(default=None, description="Words in the entries' keys or titles.")
    order: EntryOrder = Field(
        default=EntryOrder.CREATION, description="`creation` (the corpus's order) or `key`."
    )
    segment_type: str | None = Field(
        default=None,
        description="The kind of segment the search is limited to: the labels named count "
        "only where they lie in it, as in the search.",
    )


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
    corpus, head = await _permitted_import(corpus_id, caller, body.expected_version)
    result = await caller.content.corpora.import_documents(
        corpus_id=corpus,
        request=CorpusImportRequest(
            records=tuple(body.documents), mode=body.mode, segmentation=body.segmentation
        ),
        expected_version=head,
        actor=caller.principal.user_id,
    )
    return CorpusImportResultBody.of(result)


@corpora_router.post(
    "/corpora/{corpus_id}/imports/json-lines",
    summary="Import a JSON Lines file of documents (one {key, text, metadata} per line), "
    "optionally with a new segmentation, as one new corpus version, or with "
    "`proposal_title` propose it for the corpus's curators (once per `client_key`)",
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
) -> CorpusImportResultBody | CorpusImportProposalBody:
    if query.proposal_title is None and query.client_key is not None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A client key names a proposal: give proposal_title with it.",
            details={"field": "client_key", "rule": "only_with_proposal_title"},
        )
    if query.proposal_title is None:
        corpus, head = await _permitted_import(corpus_id, caller, query.expected_version)
    elif query.expected_version is not None:
        # A proposal is planned on the latest version; its merge checks that it still is.
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A proposed import is planned on the corpus's latest version: omit expected_version.",
            details={"field": "expected_version", "rule": "not_with_proposal_title"},
        )
    else:
        corpus = await _permitted_corpus(corpus_id, caller, Action.PROPOSE_CHANGE)
    corpora = caller.content.corpora
    body = await bounded_import_body(request, corpora.maximum_import_bytes)
    imported = CorpusImportRequest(
        records=corpora.parse_json_lines_import(body),
        mode=query.mode,
        segmentation=query.segmentation,
    )
    if query.proposal_title is not None:
        proposal = await caller.content.corpus_change_sets.propose_import(
            corpus_id=corpus,
            request=imported,
            title=query.proposal_title,
            actor=caller.principal.user_id,
            origin=ChangeSetOrigin(()),
            provenance=None,
            client_key=query.client_key,
        )
        return CorpusImportProposalBody(
            proposed_change_set_id=None if proposal is None else str(proposal.record.change_set_id)
        )
    result = await corpora.import_documents(
        corpus_id=corpus,
        request=imported,
        expected_version=head,
        actor=caller.principal.user_id,
    )
    return CorpusImportResultBody.of(result)


@corpora_router.get(
    "/corpora/{corpus_id}/import-route",
    summary="Whether the caller's import into the corpus is written directly or proposed",
    responses=CONTENT_READ_RESPONSES,
)
async def read_import_route(corpus_id: str, caller: Caller) -> CorpusImportRouteBody:
    corpus = await _permitted_corpus(corpus_id, caller, Action.PROPOSE_CHANGE)
    _, curated = await _import_head(corpus, caller)
    direct = curated is None or await caller.curates_corpus(curated, corpus)
    return CorpusImportRouteBody(
        route=CorpusImportRoute.DIRECT if direct else CorpusImportRoute.PROPOSAL
    )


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
    summary="One page of the documents in a corpus version, with what is attached to each",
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
    listing = await caller.content.document_attachments.list_documents(
        reference,
        query=search.query or "",
        attached=search.attached_filter(),
        order=search.order,
        offset=search.offset,
        limit=search.limit,
        segment_type=search.segment_type,
    )
    return DocumentListingBody.of(listing)


async def _permitted_corpus(corpus_id: str, caller: ContentCaller, action: Action) -> CollectionId:
    corpus = CollectionId.parse(corpus_id)
    record = await caller.content.corpora.corpus(corpus)
    await caller.require(action, record.project_id)
    return corpus


async def _permitted_import(
    corpus_id: str, caller: ContentCaller, expected_version: str | None
) -> tuple[CollectionId, GitObjectId]:
    """A first import needs `propose_change`; once the corpus holds documents, importing
    directly replaces what annotations and data read, so it needs a curator of the corpus
    (Q-30, security review M-4). Others propose a corpus change set instead. The head this
    was decided on, which the write must still find: another expected version was not
    decided on, and is refused as the service refuses a stale one."""
    corpus = await _permitted_corpus(corpus_id, caller, Action.PROPOSE_CHANGE)
    head, curated = await _import_head(corpus, caller)
    if curated is not None:
        await caller.require_corpus_curation(curated, corpus)
    if expected_version is not None and GitObjectId.parse(expected_version) != head:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The corpus has another version than the one this import was prepared for.",
            details={"expected_version": expected_version, "current_version": str(head)},
        )
    return corpus, head


async def _import_head(
    corpus: CollectionId, caller: ContentCaller
) -> tuple[GitObjectId, ProjectId | None]:
    """The corpus's latest commit, and its project when importing into it directly needs its
    curator there: it holds documents. `None` for a corpus without any."""
    corpora = caller.content.corpora
    latest = await corpora.latest_version(corpus)
    if (await corpora.list_documents(latest, offset=0, limit=1)).total_document_count == 0:
        return latest.commit, None
    return latest.commit, (await corpora.corpus(corpus)).project_id
