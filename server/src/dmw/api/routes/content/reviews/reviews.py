"""Reviews of change sets: the review state, curator decisions, the merge with its
acknowledgement, the conflict check and the review list (docs/components/reviews.md).

Reading needs `read_project`. Deciding needs `review_change` on at least one touched item:
module A answers item by item, and the covered items go to module B with the decision
(R-1), with whether the project has more than one member (four eyes on tools, R-2).
Whether a merge may happen is B's rule (R-2, R-3). A change set that touches nothing has
nothing to review: any contributor may scrap it, and it cannot be merged.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import uuid
from typing import Annotated, Final

from fastapi import APIRouter, Depends, Query, Request

from dmw.accounts import Action, InstallationResource, ProjectResource
from dmw.api.content_ports import AccountsHistoricalActors
from dmw.api.maintained_rebuild_bodies import MaintainedRebuildBody
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
    content_caller,
)
from dmw.api.routes.content.reviews.conflict_check_bodies import ConflictCheckBody
from dmw.api.routes.content.reviews.imported_review_bodies import ImportedReviewBody
from dmw.api.routes.content.reviews.review_bodies import (
    DecisionRequestBody,
    MergeRequestBody,
    ReviewListEntryBody,
    ReviewViewBody,
)
from dmw.api.screened_bodies import SCREENED_BODY_REFUSED, screened_body
from dmw.content.public.project import ItemLocation
from dmw.content.public.reviews import (
    ReviewDecisionKind,
    ReviewListView,
    ReviewView,
    review_actions,
)
from dmw.content.public.services import NO_MAINTAINED_BLOCKS
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.refs import GitObjectId
from dmw.threads import MergeAcknowledgementAnswer, ReleaseAnswer, ReviewAnswer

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
async def read_review(
    change_set_id: str,
    caller: Caller,
    request: Request,
    *,
    merge_blocks: Annotated[
        bool,
        Query(
            description="False for a reader that never shows what blocks a merge, such as "
            "a seed's replay: the head is then not compared with its base, and "
            "`merge_blocks` is null (reviews.md R-3)."
        ),
    ] = True,
) -> ReviewViewBody:
    change_set, project_id, touched = await _review_context(change_set_id, caller)
    await caller.require(Action.READ_PROJECT, project_id)
    view = await _review_view(caller, change_set, project_id, touched, merge_blocks=merge_blocks)
    return await _review_body(
        request, caller, view, historical_review=await _imported_review(change_set, caller)
    )


@reviews_router.post(
    "/content/change-sets/{change_set_id}/decisions",
    dependencies=[Depends(content_caller), Depends(screened_body)],
    summary="Approve, request changes on, or scrap exactly the reviewed head",
    responses={**REVIEW_WRITE_RESPONSES, 422: SCREENED_BODY_REFUSED},
)
async def decide(
    change_set_id: str, body: DecisionRequestBody, caller: Caller, request: Request
) -> ReviewViewBody:
    change_set, project_id, touched = await _review_context(change_set_id, caller)
    kind = ReviewDecisionKind(body.kind)
    answer = ReviewAnswer(
        decision=kind, reviewed_head=GitObjectId.parse(body.reviewed_head), comment=body.comment
    )
    if await _answered_in_review_step(request, caller, change_set, answer):
        return await _review_body(
            request, caller, await _review_view(caller, change_set, project_id, touched)
        )
    # No Thread step decides this change set yet (made outside a Workflow): module B
    # decides directly until ensured review Threads exist (one_owner_baseline.toml).
    covered = await caller.covered_for_decision(project_id, touched, kind, change_set)
    await caller.content.reviews.decide(
        change_set,
        kind=kind,
        reviewed_head=GitObjectId.parse(body.reviewed_head),
        covered_items=covered,
        comment=body.comment,
        actor=caller.principal.user_id,
        reviewer_grants=await caller.curation_grants_for(project_id, tuple(covered)),
        second_reviewer_required=await caller.second_reviewer_required(project_id),
    )
    # The page as the caller sees it, own work included, as GET and a Run's step answer it.
    return await _review_body(
        request, caller, await _review_view(caller, change_set, project_id, touched)
    )


@reviews_router.post(
    "/content/change-sets/{change_set_id}/merge",
    dependencies=[Depends(content_caller), Depends(screened_body)],
    summary="Merge exactly the reviewed head once every touched item is approved",
    responses={**REVIEW_WRITE_RESPONSES, 422: SCREENED_BODY_REFUSED},
)
async def merge(
    change_set_id: str, body: MergeRequestBody, caller: Caller, request: Request
) -> ReviewViewBody:
    change_set, project_id, touched = await _review_context(change_set_id, caller)
    if not touched:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The change set changes no item, so there is nothing to review or merge.",
            details={"change_set_id": change_set_id, "field": "change_set"},
        )
    release = body.release()
    acknowledgement = body.acknowledgement
    if acknowledgement is not None and acknowledgement.replays_recorded_history:
        # Who may restore a seed's recorded reviews may replay its recorded merges (ADR-0027).
        await caller.accounts.access.require(
            caller.principal, Action.MANAGE_ACCOUNTS, InstallationResource()
        )
    answer = ReviewAnswer(
        decision=ReviewDecisionKind.MERGE,
        reviewed_head=GitObjectId.parse(body.reviewed_head),
        comment=body.reason,
        acknowledgement=(
            MergeAcknowledgementAnswer(
                check_run_id=acknowledgement.check_run_id,
                conflict_check_id=acknowledgement.conflict_check_id,
                note=acknowledgement.note,
            )
            if acknowledgement is not None
            else None
        ),
        release=ReleaseAnswer.of(release) if release is not None else None,
    )
    if await _answered_in_review_step(request, caller, change_set, answer):
        # The Workflow's merge step has merged by now, as the curator who asked.
        return await _review_body(
            request, caller, await _review_view(caller, change_set, project_id, touched)
        )
    # No Thread step decides this change set yet: as in `decide`.
    covered = await caller.covered_for_decision(
        project_id, touched, ReviewDecisionKind.MERGE, change_set
    )
    await caller.content.reviews.merge(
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
    # The page as the caller sees it, own work included, as GET and a Run's step answer it.
    return await _review_body(
        request, caller, await _review_view(caller, change_set, project_id, touched)
    )


@reviews_router.post(
    "/content/change-sets/{change_set_id}/conflict-checks",
    summary="Run the conflict check on the change set's head again",
    responses=CONTENT_WRITE_RESPONSES,
)
async def run_conflict_check(change_set_id: str, caller: Caller) -> ConflictCheckBody:
    change_set, project_id, _ = await _review_context(change_set_id, caller)
    await caller.require(Action.PROPOSE_CHANGE, project_id)
    run = await caller.content.project_change_sets.run_conflict_check(change_set)
    return ConflictCheckBody.of(run, await caller.content.impact.term_dependents(project_id, run))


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


async def _review_view(
    caller: ContentCaller,
    change_set: ChangeSetId,
    project_id: ProjectId,
    touched: tuple[ItemLocation, ...],
    *,
    merge_blocks: bool = True,
) -> ReviewView:
    return await caller.content.reviews.review_view(
        change_set,
        caller_covered=await caller.coverage_of(project_id, touched),
        own_work=await caller.own_work(project_id, change_set),
        caller=caller.principal.user_id,
        second_reviewer_required=await caller.second_reviewer_required(project_id),
        merge_blocks=merge_blocks,
    )


async def _answered_in_review_step(
    request: Request, caller: ContentCaller, change_set: ChangeSetId, answer: ReviewAnswer
) -> bool:
    """Whether the change set's review step in its Thread took the answer (ADR-0026-D6):
    the routes act through the step that decides the change set, never beside it."""
    answered = await application_resources(request).threads.change_set_reviews.answer_subject(
        change_set,
        answer=answer,
        client_key=f"review-route-{uuid.uuid4()}",
        actor=caller.principal.user_id,
    )
    return answered is not None


async def _review_context(
    change_set_id: str, caller: ContentCaller
) -> tuple[ChangeSetId, ProjectId, tuple[ItemLocation, ...]]:
    change_set = ChangeSetId.parse(change_set_id)
    service = caller.content.project_change_sets
    _, collection = await service.project_change_set(change_set)
    await caller.require(Action.READ_PROJECT, collection.project_id)
    return change_set, collection.project_id, await service.touched_items(change_set)


async def _review_body(
    request: Request,
    caller: ContentCaller,
    view: ReviewView,
    *,
    historical_review: ImportedReviewBody | None = None,
) -> ReviewViewBody:
    """Accounts owns names; membership cannot name an installation or a former member. B
    decides the caller's actions, with A's permissions in the change set's own project and C's
    answer whether the Run's review step that decides it takes an answer; D's accepted
    results that use a term the conflict check found changed come through B's impact port."""
    proposer = view.change_set.record.opened_by
    names = await caller.accounts.users.display_names([proposer])
    project = ProjectResource(view.change_set.project_id)
    may = caller.accounts.access.can
    threads = application_resources(request).threads
    step = threads.change_set_reviews
    change_set = view.change_set.record.change_set_id
    maintained = (
        await caller.content.maintained_items.blocks_now(change_set)
        if view.merge_blocks is not None
        else NO_MAINTAINED_BLOCKS
    )
    head = view.change_set.diff.head
    document_view = (
        await caller.content.document_views.brought_now(view.change_set.record, head)
        if view.merge_blocks is not None
        else ()
    )
    view_update = (
        await caller.content.document_views.update_offer(
            view.change_set.record, head, document_view, view.conflict_check.outcome.term_changes
        )
        if document_view and view.conflict_check is not None
        else None
    )
    actions = review_actions(
        view,
        may_propose=await may(caller.principal, Action.PROPOSE_CHANGE, project),
        may_comment=await may(caller.principal, Action.COMMENT, project),
        answering=await step.subject_refusal(change_set),
        blocked_beside=maintained.any or bool(document_view),
    )
    rebuild = (
        MaintainedRebuildBody.of(
            change_set, head, await threads.maintained_rebuilds.at_head(change_set, head)
        )
        if maintained.items
        else None
    )
    check = view.conflict_check
    return ReviewViewBody.of(
        view,
        actions=actions,
        proposer_name=names.get(proposer),
        historical_review=historical_review,
        maintained=maintained,
        rebuild=rebuild,
        document_view=document_view,
        view_update=view_update,
        dependents=(
            await caller.content.impact.term_dependents(view.change_set.project_id, check)
            if check is not None
            else ()
        ),
        maintain_offers=(
            await caller.content.maintain_offers.offers(
                change_set, check.derived_artifacts, head=head
            )
            if check is not None and view.merge_blocks is not None
            else ()
        ),
        module_updates=await caller.content.term_alignments.module_updates(change_set),
        upstream_changes=await caller.content.term_alignments.upstream_changes(change_set),
    )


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
