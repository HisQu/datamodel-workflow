"""Change sets of a project's content (content spec D-5, D-12, D-13).

Proposing, committing, resubmitting, reopening and running checks need `propose_change`
in the project; reading needs `read_project`. Merge, send back and scrap are review
outcomes (FR-VERSION-3): they need `review_change` on every item the change set touches
(FR-ACCESS-3). A change set that touches nothing cannot be merged, and contributors may
scrap it. Review comments follow in M5.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.content.change_set_bodies import (
    ChangeSetBody,
    ChangeSetCommitBody,
    ChangeSetProposalBody,
    ChangeSetViewBody,
    CheckRunBody,
    MergeBody,
    TransitionBody,
)
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.content import ChangeSetRecord, ChangeSetState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.refs import GitObjectId

DEFAULT_PAGE_SIZE: Final = 50

CHANGE_SET_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_WRITE_RESPONSES,
    409: problem_response_documentation(
        "`content_version_conflict` (the change set moved; read it again), "
        "`illegal_state_transition` or `change_set_merge_conflict`."
    ),
    422: problem_response_documentation(
        "`request_validation_failed`, `rdf_syntax_invalid` or `invalid_value`."
    ),
}

change_sets_router = APIRouter(tags=["change sets"])


@change_sets_router.post(
    "/projects/{project_id}/content/change-sets",
    summary="Propose a change set with item edits; it is checked at once",
    status_code=HTTPStatus.CREATED,
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def propose_change_set(
    project_id: str, body: ChangeSetProposalBody, caller: Caller
) -> ChangeSetViewBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    view = await caller.content.project_change_sets.propose_change_set(
        project_id=project,
        title=body.title,
        edits=[edit.to_edit() for edit in body.edits],
        actor=caller.principal.user_id,
    )
    return ChangeSetViewBody.of(view)


@change_sets_router.get(
    "/projects/{project_id}/content/change-sets",
    summary="The project's change sets, newest first",
    responses=CONTENT_READ_RESPONSES,
)
async def list_change_sets(
    project_id: str,
    caller: Caller,
    state: ChangeSetState | None = None,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> list[ChangeSetBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    records = await caller.content.project_change_sets.list_change_sets(
        project, state=state, limit=limit
    )
    return [ChangeSetBody.of(record, project) for record in records]


@change_sets_router.get(
    "/content/change-sets/{change_set_id}",
    summary="A change set with its triple-level diff and the checks of its head",
    responses=CONTENT_READ_RESPONSES,
)
async def read_change_set(change_set_id: str, caller: Caller) -> ChangeSetViewBody:
    change_set = await _permitted_change_set(change_set_id, caller, Action.READ_PROJECT)
    return ChangeSetViewBody.of(
        await caller.content.project_change_sets.change_set_view(change_set)
    )


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/commits",
    summary="Commit item edits on the head the caller saw; the new head is checked",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def commit_item_edits(
    change_set_id: str, body: ChangeSetCommitBody, caller: Caller
) -> ChangeSetViewBody:
    change_set = await _permitted_change_set(change_set_id, caller, Action.PROPOSE_CHANGE)
    view = await caller.content.project_change_sets.commit_item_edits(
        change_set,
        expected_head=GitObjectId.parse(body.expected_head),
        edits=[edit.to_edit() for edit in body.edits],
        actor=caller.principal.user_id,
    )
    return ChangeSetViewBody.of(view)


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/checks",
    summary="Run the checks on the change set's head again",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def run_checks(change_set_id: str, caller: Caller) -> CheckRunBody:
    change_set = await _permitted_change_set(change_set_id, caller, Action.PROPOSE_CHANGE)
    return CheckRunBody.of(await caller.content.project_change_sets.run_checks(change_set))


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/resubmit",
    summary="Resubmit a change set that was sent back; it is checked again",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def resubmit_change_set(
    change_set_id: str, body: TransitionBody, caller: Caller
) -> ChangeSetViewBody:
    change_set = await _permitted_change_set(change_set_id, caller, Action.PROPOSE_CHANGE)
    view = await caller.content.project_change_sets.resubmit_change_set(
        change_set, actor=caller.principal.user_id, reason=body.reason
    )
    return ChangeSetViewBody.of(view)


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/reopen",
    summary="Reopen a scrapped change set",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def reopen_change_set(
    change_set_id: str, body: TransitionBody, caller: Caller
) -> ChangeSetViewBody:
    change_set = await _permitted_change_set(change_set_id, caller, Action.PROPOSE_CHANGE)
    await caller.content.change_sets.reopen_change_set(
        change_set, actor=caller.principal.user_id, reason=body.reason
    )
    return await _view(change_set, caller)


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/send-back",
    summary="Send a change set back with feedback (review outcome)",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def send_back_change_set(
    change_set_id: str, body: TransitionBody, caller: Caller
) -> ChangeSetViewBody:
    change_set = await _reviewed_change_set(change_set_id, caller, allow_empty=False)
    await caller.content.change_sets.send_back_change_set(
        change_set, actor=caller.principal.user_id, reason=body.reason
    )
    return await _view(change_set, caller)


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/scrap",
    summary="Scrap a change set as redundant or outdated (review outcome)",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def scrap_change_set(
    change_set_id: str, body: TransitionBody, caller: Caller
) -> ChangeSetViewBody:
    change_set = await _reviewed_change_set(change_set_id, caller, allow_empty=True)
    await caller.content.change_sets.scrap_change_set(
        change_set, actor=caller.principal.user_id, reason=body.reason
    )
    return await _view(change_set, caller)


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/merge",
    summary="Merge exactly the reviewed head, all items or none (review outcome)",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def merge_change_set(
    change_set_id: str, body: MergeBody, caller: Caller
) -> ChangeSetViewBody:
    change_set = await _reviewed_change_set(change_set_id, caller, allow_empty=False)
    await caller.content.change_sets.merge_change_set(
        change_set,
        reviewed_head=GitObjectId.parse(body.reviewed_head),
        actor=caller.principal.user_id,
        reason=body.reason,
    )
    return await _view(change_set, caller)


async def _permitted_change_set(
    change_set_id: str, caller: ContentCaller, action: Action
) -> ChangeSetId:
    change_set = ChangeSetId.parse(change_set_id)
    _, collection = await caller.content.project_change_sets.project_change_set(change_set)
    await caller.require(action, collection.project_id)
    return change_set


async def _reviewed_change_set(
    change_set_id: str, caller: ContentCaller, *, allow_empty: bool
) -> ChangeSetId:
    """The change set, if the caller curates every item it touches. With nothing touched
    there is nothing to review: scrapping it needs `propose_change`, merging is refused."""
    change_set = ChangeSetId.parse(change_set_id)
    service = caller.content.project_change_sets
    record, collection = await service.project_change_set(change_set)
    touched = await service.touched_items(change_set)
    if touched:
        await caller.require(Action.READ_PROJECT, collection.project_id)
        await caller.require_review_of(collection.project_id, touched)
        return change_set
    if not allow_empty:
        raise _nothing_to_review(record)
    await caller.require(Action.PROPOSE_CHANGE, collection.project_id)
    return change_set


async def _view(change_set: ChangeSetId, caller: ContentCaller) -> ChangeSetViewBody:
    return ChangeSetViewBody.of(
        await caller.content.project_change_sets.change_set_view(change_set)
    )


def _nothing_to_review(record: ChangeSetRecord) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        "The change set changes no item, so there is nothing to review or merge.",
        details={"change_set_id": str(record.change_set_id), "field": "change_set"},
    )
