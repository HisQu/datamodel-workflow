"""Reviews of change sets: the review state, curator decisions, the merge with its
acknowledgement, the conflict check and the review list (docs/components/reviews.md).

Reading needs `read_project`. Deciding needs `review_change` on at least one touched item:
module A answers item by item, and the covered items go to module B with the decision
(R-1), with whether the project has more than one member (four eyes on tools, R-2).
Whether a merge may happen is B's rule (R-2, R-3). A change set that touches nothing has
nothing to review: any contributor may scrap it, and it cannot be merged.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action, InstallationResource
from dmw.api.content_ports import AccountsHistoricalActors
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.api.routes.content.reviews.review_bodies import (
    ConflictCheckBody,
    DecisionRequestBody,
    ImportedReviewBody,
    MergeRequestBody,
    ReviewListEntryBody,
    ReviewViewBody,
)
from dmw.content.public.project import ItemLocation
from dmw.content.public.reviews import ReviewDecisionKind, ReviewListView
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.refs import GitObjectId

DEFAULT_PAGE_SIZE: Final = 50

REVIEW_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_WRITE_RESPONSES,
    409: problem_response_documentation(
        "`review_decision_stale` (the head or the runs moved; read it again), "
        "`review_approvals_missing`, `review_acknowledgement_required`, "
        "`illegal_state_transition` or `change_set_merge_conflict`."
    ),
    422: problem_response_documentation("`request_validation_failed` or `invalid_value`."),
}

reviews_router = APIRouter(tags=["reviews"])


@reviews_router.get(
    "/content/change-sets/{change_set_id}/review",
    summary="A change set as its review shows it: diff, checks, conflicts, decisions",
    responses=CONTENT_READ_RESPONSES,
)
async def read_review(change_set_id: str, caller: Caller) -> ReviewViewBody:
    change_set, project_id, touched = await _review_context(change_set_id, caller)
    await caller.require(Action.READ_PROJECT, project_id)
    view = await caller.content.reviews.review_view(
        change_set,
        caller_covered=await caller.coverage_of(project_id, touched),
        caller=caller.principal.user_id,
        second_reviewer_required=await caller.second_reviewer_required(project_id),
    )
    return ReviewViewBody.of(view, historical_review=await _imported_review(change_set, caller))


@reviews_router.post(
    "/content/change-sets/{change_set_id}/decisions",
    summary="Approve, request changes on, or scrap exactly the reviewed head",
    responses=REVIEW_WRITE_RESPONSES,
)
async def decide(change_set_id: str, body: DecisionRequestBody, caller: Caller) -> ReviewViewBody:
    change_set, project_id, touched = await _review_context(change_set_id, caller)
    kind = ReviewDecisionKind(body.kind)
    covered = await _covered_for_decision(caller, project_id, touched, kind)
    view = await caller.content.reviews.decide(
        change_set,
        kind=kind,
        reviewed_head=GitObjectId.parse(body.reviewed_head),
        covered_items=covered,
        comment=body.comment,
        actor=caller.principal.user_id,
        reviewer_grants=await caller.curation_grants_for(project_id, tuple(covered)),
        second_reviewer_required=await caller.second_reviewer_required(project_id),
    )
    return ReviewViewBody.of(view)


@reviews_router.post(
    "/content/change-sets/{change_set_id}/merge",
    summary="Merge exactly the reviewed head once every touched item is approved",
    responses=REVIEW_WRITE_RESPONSES,
)
async def merge(change_set_id: str, body: MergeRequestBody, caller: Caller) -> ReviewViewBody:
    change_set, project_id, touched = await _review_context(change_set_id, caller)
    if not touched:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The change set changes no item, so there is nothing to review or merge.",
            details={"change_set_id": change_set_id, "field": "change_set"},
        )
    covered = await _covered_for_decision(caller, project_id, touched, ReviewDecisionKind.MERGE)
    view = await caller.content.reviews.merge(
        change_set,
        reviewed_head=GitObjectId.parse(body.reviewed_head),
        covered_items=covered,
        acknowledgement=(
            body.acknowledgement.to_request() if body.acknowledgement is not None else None
        ),
        reason=body.reason,
        actor=caller.principal.user_id,
        reviewer_grants=await caller.curation_grants_for(project_id, tuple(covered)),
        second_reviewer_required=await caller.second_reviewer_required(project_id),
        release=body.release(),
    )
    return ReviewViewBody.of(view)


@reviews_router.post(
    "/content/change-sets/{change_set_id}/conflict-checks",
    summary="Run the conflict check on the change set's head again",
    responses=CONTENT_WRITE_RESPONSES,
)
async def run_conflict_check(change_set_id: str, caller: Caller) -> ConflictCheckBody:
    change_set, project_id, _ = await _review_context(change_set_id, caller)
    await caller.require(Action.PROPOSE_CHANGE, project_id)
    run = await caller.content.project_change_sets.run_conflict_check(change_set)
    return ConflictCheckBody.of(run)


@reviews_router.get(
    "/projects/{project_id}/reviews",
    summary="The project's reviews: open, waiting for the caller, or recently merged",
    responses=CONTENT_READ_RESPONSES,
)
async def list_reviews(
    project_id: str,
    caller: Caller,
    view: ReviewListView = ReviewListView.OPEN,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> list[ReviewListEntryBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    entries = await caller.content.reviews.list_reviews(
        project,
        view=view,
        caller=caller.principal.user_id,
        coverage_of=caller.coverage_of,
        limit=limit,
        second_reviewer_required=await caller.second_reviewer_required(project),
    )
    return [ReviewListEntryBody.of(entry, project) for entry in entries]


async def _review_context(
    change_set_id: str, caller: ContentCaller
) -> tuple[ChangeSetId, ProjectId, tuple[ItemLocation, ...]]:
    change_set = ChangeSetId.parse(change_set_id)
    service = caller.content.project_change_sets
    _, collection = await service.project_change_set(change_set)
    await caller.require(Action.READ_PROJECT, collection.project_id)
    return change_set, collection.project_id, await service.touched_items(change_set)


async def _imported_review(
    change_set: ChangeSetId, caller: ContentCaller
) -> ImportedReviewBody | None:
    """A seed's historical reviews. Administrators also see emails and how each actor maps
    to an account here; other readers see display names only."""
    history = await caller.content.review_history.imported(change_set)
    if history is None:
        return None
    if not await caller.accounts.access.can(
        caller.principal, Action.MANAGE_ACCOUNTS, InstallationResource()
    ):
        return ImportedReviewBody.of(history, with_accounts=False)
    attributed = await caller.content.review_history.attributed(
        history, AccountsHistoricalActors(caller.accounts, caller.principal)
    )
    return ImportedReviewBody.of(attributed, with_accounts=True)


async def _covered_for_decision(
    caller: ContentCaller,
    project_id: ProjectId,
    touched: tuple[ItemLocation, ...],
    kind: ReviewDecisionKind,
) -> frozenset[ItemLocation]:
    """The touched items the caller curates; `PERMISSION_DENIED` if none. Scrapping a
    change set that touches nothing needs `propose_change` instead."""
    if not touched and kind is ReviewDecisionKind.SCRAP:
        await caller.require(Action.PROPOSE_CHANGE, project_id)
        return frozenset()
    covered = await caller.coverage_of(project_id, touched)
    if not covered:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "You may not review change here: you curate none of the items it changes.",
            details={"action": Action.REVIEW_CHANGE.value, "resource_kind": "item"},
        )
    return covered
