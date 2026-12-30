"""Corpus change sets: imports a Workflow proposed for the Thread's corpus, which a curator
of the corpus merges or scraps (Q-30, FR-VERSION-3).

Reading needs `read_project` in the corpus's project; merging and scrapping need
`review_change` on the corpus, which a curator assignment of kind `corpus` grants (for
every corpus of the project, or for one). No `from __future__ import annotations`: FastAPI
reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Depends, Query

from dmw.accounts import Action
from dmw.api.routes.content.change_sets.change_set_bodies import ChangeSetBody, TransitionBody
from dmw.api.routes.content.change_sets.corpus_change_set_bodies import (
    CorpusChangeSetBody,
    CorpusMergeBody,
    CorpusSegmentPageBody,
    TextReplacementBody,
)
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
    content_caller,
)
from dmw.api.screened_bodies import SCREENED_BODY_REFUSED, screened_body
from dmw.content.public.reviews import ImpactAcknowledgement
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId
from dmw.kernel.refs import GitObjectId, SegmentPath

DEFAULT_PAGE_SIZE: Final = 50
CORPUS_REVIEW_READ_RESPONSES: Final = {
    **CONTENT_READ_RESPONSES,
    409: CONTENT_WRITE_RESPONSES[409],
    422: CONTENT_WRITE_RESPONSES[422],
}

corpus_change_sets_router = APIRouter(tags=["corpus change sets"])


@corpus_change_sets_router.get(
    "/projects/{project_id}/corpus-change-sets",
    summary="Proposed imports into the project's corpora, newest first",
    responses=CORPUS_REVIEW_READ_RESPONSES,
)
async def list_corpus_change_sets(
    project_id: str,
    caller: Caller,
    state: ChangeSetState | None = None,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> list[ChangeSetBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    records = await caller.content.corpus_change_sets.list_for_project(
        project, state=state, limit=limit
    )
    return [ChangeSetBody.of(record, project) for record in records]


@corpus_change_sets_router.get(
    "/content/corpus-change-sets/{change_set_id}",
    summary="A proposed corpus import: its documents, where they came from, and its state",
    responses=CORPUS_REVIEW_READ_RESPONSES,
)
async def read_corpus_change_set(
    change_set_id: str,
    caller: Caller,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
    reviewed_head: str | None = None,
) -> CorpusChangeSetBody:
    change_set = await _readable(change_set_id, caller)
    view = await caller.content.corpus_change_sets.view(
        change_set,
        offset=offset,
        limit=limit,
        reviewed_head=GitObjectId.parse(reviewed_head) if reviewed_head else None,
    )
    may_review = await caller.curates_corpus(view.corpus.project_id, view.corpus.collection_id)
    return CorpusChangeSetBody.of(view, may_review=may_review)


@corpus_change_sets_router.get(
    "/content/corpus-change-sets/{change_set_id}/documents/{item_id}/segments",
    summary="A page of segment text changes, with complete counts for this document",
    responses=CORPUS_REVIEW_READ_RESPONSES,
)
async def read_corpus_document_segments(  # noqa: PLR0913 - HTTP path and page coordinates
    *,
    change_set_id: str,
    item_id: str,
    reviewed_head: str,
    caller: Caller,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> CorpusSegmentPageBody:
    change_set = await _readable(change_set_id, caller)
    page = await caller.content.corpus_change_sets.document_segments(
        change_set,
        ItemId.parse(item_id),
        reviewed_head=GitObjectId.parse(reviewed_head),
        offset=offset,
        limit=limit,
    )
    return CorpusSegmentPageBody.of(page)


@corpus_change_sets_router.get(
    "/content/corpus-change-sets/{change_set_id}/documents/{item_id}/text-diff",
    summary="An exact replacement text diff, paged by Unicode code points on each side",
    responses=CORPUS_REVIEW_READ_RESPONSES,
)
async def read_corpus_segment_diff(  # noqa: PLR0913 - HTTP path and page coordinates
    *,
    change_set_id: str,
    item_id: str,
    reviewed_head: str,
    caller: Caller,
    path: str = "",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> TextReplacementBody:
    change_set = await _readable(change_set_id, caller)
    diff = await caller.content.corpus_change_sets.segment_diff(
        change_set,
        ItemId.parse(item_id),
        reviewed_head=GitObjectId.parse(reviewed_head),
        path=SegmentPath.parse(path) if path else None,
        offset=offset,
        limit=limit,
    )
    return TextReplacementBody.of(diff)


@corpus_change_sets_router.post(
    "/content/corpus-change-sets/{change_set_id}/merge",
    dependencies=[Depends(content_caller), Depends(screened_body)],
    summary="Merge the reviewed import: a new corpus version (its curators, or its author alone)",
    responses={**CONTENT_WRITE_RESPONSES, 422: SCREENED_BODY_REFUSED},
)
async def merge_corpus_change_set(
    change_set_id: str, body: CorpusMergeBody, caller: Caller
) -> CorpusChangeSetBody:
    """Curators, or its author where the project's rules count it as their own work
    (`merges_corpus_change`; Johannes, 14 Dec, "Frictionless by default"), merge with impact
    acknowledgement."""
    change_set = ChangeSetId.parse(change_set_id)
    if not await caller.merges_corpus_change(change_set):
        await _reviewable(change_set_id, caller)  # refuses as before, naming the grant
    await caller.content.corpus_change_sets.merge(
        change_set,
        reviewed_head=GitObjectId.parse(body.reviewed_head),
        actor=caller.principal.user_id,
        reason=body.reason,
        impact_acknowledgement=(
            ImpactAcknowledgement(body.impact_acknowledgement.note)
            if body.impact_acknowledgement is not None
            else None
        ),
    )
    return await _body(change_set, caller)


@corpus_change_sets_router.post(
    "/content/corpus-change-sets/{change_set_id}/scrap",
    dependencies=[Depends(content_caller), Depends(screened_body)],
    summary="Scrap the proposed import (curators of the corpus only)",
    responses={**CONTENT_WRITE_RESPONSES, 422: SCREENED_BODY_REFUSED},
)
async def scrap_corpus_change_set(
    change_set_id: str, body: TransitionBody, caller: Caller
) -> CorpusChangeSetBody:
    change_set = await _reviewable(change_set_id, caller)
    await caller.content.corpus_change_sets.scrap(
        change_set, actor=caller.principal.user_id, reason=body.reason
    )
    return await _body(change_set, caller)


async def _readable(change_set_id: str, caller: ContentCaller) -> ChangeSetId:
    change_set = ChangeSetId.parse(change_set_id)
    _, corpus = await caller.content.corpus_change_sets.corpus_change_set(change_set)
    await caller.require(Action.READ_PROJECT, corpus.project_id)
    return change_set


async def _reviewable(change_set_id: str, caller: ContentCaller) -> ChangeSetId:
    change_set = ChangeSetId.parse(change_set_id)
    _, corpus = await caller.content.corpus_change_sets.corpus_change_set(change_set)
    await caller.require_corpus_curation(corpus.project_id, corpus.collection_id)
    return change_set


async def _body(change_set: ChangeSetId, caller: ContentCaller) -> CorpusChangeSetBody:
    view = await caller.content.corpus_change_sets.view(change_set)
    may_review = await caller.curates_corpus(view.corpus.project_id, view.corpus.collection_id)
    return CorpusChangeSetBody.of(view, may_review=may_review)
