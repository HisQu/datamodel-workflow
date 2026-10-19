"""Corpus change sets: imports a Workflow proposed for the Thread's corpus, which a curator
of the corpus merges or scraps (Q-30, FR-VERSION-3).

Reading needs `read_project` in the corpus's project; merging and scrapping need
`review_change` on the corpus, which a curator assignment of kind `corpus` grants (for
every corpus of the project, or for one). No `from __future__ import annotations`: FastAPI
reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.routes.content.change_set_bodies import ChangeSetBody, TransitionBody
from dmw.api.routes.content.corpus_change_set_bodies import CorpusChangeSetBody, CorpusMergeBody
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.content import ChangeSetState
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.refs import GitObjectId

DEFAULT_PAGE_SIZE: Final = 50

corpus_change_sets_router = APIRouter(tags=["corpus change sets"])


@corpus_change_sets_router.get(
    "/projects/{project_id}/corpus-change-sets",
    summary="Proposed imports into the project's corpora, newest first",
    responses=CONTENT_READ_RESPONSES,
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
    responses=CONTENT_READ_RESPONSES,
)
async def read_corpus_change_set(change_set_id: str, caller: Caller) -> CorpusChangeSetBody:
    change_set = await _readable(change_set_id, caller)
    return await _body(change_set, caller)


@corpus_change_sets_router.post(
    "/content/corpus-change-sets/{change_set_id}/merge",
    summary="Merge the reviewed import: a new corpus version (curators of the corpus only)",
    responses=CONTENT_WRITE_RESPONSES,
)
async def merge_corpus_change_set(
    change_set_id: str, body: CorpusMergeBody, caller: Caller
) -> CorpusChangeSetBody:
    change_set = await _reviewable(change_set_id, caller)
    await caller.content.corpus_change_sets.merge(
        change_set,
        reviewed_head=GitObjectId.parse(body.reviewed_head),
        actor=caller.principal.user_id,
        reason=body.reason,
    )
    return await _body(change_set, caller)


@corpus_change_sets_router.post(
    "/content/corpus-change-sets/{change_set_id}/scrap",
    summary="Scrap the proposed import (curators of the corpus only)",
    responses=CONTENT_WRITE_RESPONSES,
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
