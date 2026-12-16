"""Working together in review: the inbox, presence, review requests and bulk decisions
(docs/components/curation-ui.md CU-9, CU-10, Q-124).

Reading needs `read_project`, and so does the presence heartbeat. Asking someone to look
needs `comment`, and the person asked must be a project member; a request grants nothing.
Only the person asked declines a request, and only the asker withdraws it. Marking units
OK in bulk needs `review_change` on an item of every unit; keeping proposals in bulk edits
the change set's record of them, so it needs `propose_change`, as resolving one does.
These who-may rules are built provisionally, awaiting acceptance.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Query, Request, Response

from dmw.accounts import Action, ProjectResource
from dmw.api.resources import application_resources
from dmw.api.routes.content.curation_bodies import CandidateListingBody, UnitsBody
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.api.routes.content.reviews.review_collaboration_bodies import (
    BulkKeepBody,
    BulkMarkBody,
    DeclineReviewRequestBody,
    HeartbeatBody,
    InboxBody,
    NewReviewRequestBody,
    PresenceBody,
    ReviewRequestBody,
)
from dmw.api.routes.content.reviews.reviews import DEFAULT_PAGE_SIZE, REVIEW_WRITE_RESPONSES
from dmw.api.routes.data.dependencies import Caller as DataCallerDependency
from dmw.api.routes.data.knowledge_inbox import knowledge_inbox
from dmw.content.public.reviews import CandidateId, ReviewRequestId, asked_by_open_runs
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import GitObjectId, ResultKey

if TYPE_CHECKING:
    from pydantic import JsonValue

review_collaboration_router = APIRouter(tags=["reviews"])


@review_collaboration_router.get(
    "/projects/{project_id}/reviews/inbox",
    summary="What waits for the caller: to decide, sent back, own proposals, merged",
    responses=CONTENT_READ_RESPONSES,
)
async def read_inbox(
    project_id: str,
    request: Request,
    caller: Caller,
    data_caller: DataCallerDependency,
    limit: Annotated[int, Query(ge=1, le=200)] = DEFAULT_PAGE_SIZE,
) -> InboxBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    inbox = await caller.content.review_inbox.inbox(
        project,
        caller=caller.principal.user_id,
        coverage_of=caller.coverage_of,
        limit=limit,
        second_reviewer_required=await caller.second_reviewer_required(project),
    )
    knowledge = await knowledge_inbox(data_caller, project)
    asking = (*inbox.waiting_for_me, *inbox.sent_back_to_me)
    runs = {entry.review.subject.thread_id for entry in asking if entry.review.subject}
    runs |= {ResultKey.parse(entry.source).thread_id for entry in knowledge.waiting_for_me}
    closed = await application_resources(request).threads.reads.closed_among(list(runs))
    # A closed Run asks no one for anything; Reopen brings back what waits on it (15 Dec).
    knowledge.waiting_for_me = [
        entry
        for entry in knowledge.waiting_for_me
        if ResultKey.parse(entry.source).thread_id not in closed
    ]
    inbox = asked_by_open_runs(inbox, closed)
    return InboxBody.of(inbox, project).model_copy(update={"knowledge_data": knowledge})


@review_collaboration_router.put(
    "/content/change-sets/{change_set_id}/presence",
    summary="Say the review is open at a unit; answers who else is here and the head",
    responses=CONTENT_READ_RESPONSES,
)
async def beat(
    change_set_id: str, body: HeartbeatBody, caller: Caller, request: Request
) -> PresenceBody:
    change_set, _ = await caller.readable_change_set(change_set_id)
    view = await caller.content.review_presence.beat(
        change_set, user=caller.principal.user_id, unit_key=body.unit_key
    )
    rebuilds = application_resources(request).threads.maintained_rebuilds
    rebuild = await rebuilds.at_head(change_set, view.head)
    return PresenceBody.of(view, rebuild_revision=rebuild.revision if rebuild else None)


@review_collaboration_router.delete(
    "/content/change-sets/{change_set_id}/presence",
    summary="Say the review is closed",
    status_code=204,
    responses=CONTENT_READ_RESPONSES,
)
async def leave(change_set_id: str, caller: Caller) -> Response:
    change_set, _ = await caller.readable_change_set(change_set_id)
    caller.content.review_presence.leave(change_set, user=caller.principal.user_id)
    return Response(status_code=204)


@review_collaboration_router.get(
    "/content/change-sets/{change_set_id}/review-requests",
    summary="Who was asked to look at the change set, and what became of it",
    responses=CONTENT_READ_RESPONSES,
)
async def list_review_requests(change_set_id: str, caller: Caller) -> list[ReviewRequestBody]:
    change_set, _ = await caller.readable_change_set(change_set_id)
    requests = await caller.content.review_requests.list_for(change_set)
    return [ReviewRequestBody.of(request) for request in requests]


@review_collaboration_router.post(
    "/content/change-sets/{change_set_id}/review-requests",
    summary="Ask a project member to look at the change set or some of its units",
    status_code=201,
    responses=REVIEW_WRITE_RESPONSES,
)
async def ask_for_review(
    change_set_id: str, body: NewReviewRequestBody, caller: Caller
) -> ReviewRequestBody:
    change_set, project_id = await caller.readable_change_set(change_set_id)
    await caller.require(Action.COMMENT, project_id)
    asked = UserId.parse(body.asked)
    # Whoever may comment in the project, through their own membership or a group (F18).
    asked_principal = await caller.accounts.users.active_principal(asked)
    if asked_principal is None or not await caller.accounts.access.can(
        asked_principal, Action.COMMENT, ProjectResource(project_id)
    ):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Only a member of the project can be asked to look.",
            details={"field": "asked"},
        )
    if body.unit_keys:
        _, units = await caller.content.review_marks.units(change_set)
        known = {unit.key for unit in units}
        unknown: list[JsonValue] = [key for key in body.unit_keys if key not in known]
        if unknown:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The change set has no such review units at its head.",
                details={"field": "unit_keys", "unknown_unit_keys": unknown},
            )
    request = await caller.content.review_requests.request(
        change_set,
        asked=asked,
        unit_keys=body.unit_keys,
        note=body.note,
        actor=caller.principal.user_id,
    )
    return ReviewRequestBody.of(request)


@review_collaboration_router.post(
    "/content/review-requests/{request_id}/decline",
    summary="Decline a request to look, with a reason",
    responses=REVIEW_WRITE_RESPONSES,
)
async def decline_review_request(
    request_id: str, body: DeclineReviewRequestBody, caller: Caller
) -> ReviewRequestBody:
    request = await _request(request_id, caller)
    declined = await caller.content.review_requests.decline(
        request, reason=body.reason, actor=caller.principal.user_id
    )
    return ReviewRequestBody.of(declined)


@review_collaboration_router.post(
    "/content/review-requests/{request_id}/withdraw",
    summary="Withdraw a request to look",
    responses=REVIEW_WRITE_RESPONSES,
)
async def withdraw_review_request(request_id: str, caller: Caller) -> ReviewRequestBody:
    request = await _request(request_id, caller)
    withdrawn = await caller.content.review_requests.withdraw(
        request, actor=caller.principal.user_id
    )
    return ReviewRequestBody.of(withdrawn)


@review_collaboration_router.post(
    "/content/change-sets/{change_set_id}/marks/bulk-ok",
    summary="Mark several units OK at once: units with something open about them once confirmed",
    responses=REVIEW_WRITE_RESPONSES,
)
async def mark_units_ok(change_set_id: str, body: BulkMarkBody, caller: Caller) -> UnitsBody:
    change_set, project_id = await caller.readable_change_set(change_set_id)
    marks = caller.content.review_marks
    state = await marks.review_state(change_set)
    chosen = set(body.unit_keys)
    for unit in state.units:
        if (
            unit.key in chosen
            and unit.items
            and not await caller.coverage_of(project_id, unit.items)
        ):
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "You may not mark every chosen unit: you curate none of the items of one.",
                details={"action": Action.REVIEW_CHANGE.value, "unit_key": unit.key},
            )
    await caller.content.bulk_decisions.mark_ok(
        change_set,
        state=state,
        head=GitObjectId.parse(body.head),
        unit_keys=body.unit_keys,
        actor=caller.principal.user_id,
        with_findings=body.with_findings,
    )
    return UnitsBody.of(await marks.units_and_marks(change_set))


@review_collaboration_router.post(
    "/content/change-sets/{change_set_id}/candidates/bulk-keep",
    summary="Keep several new terms that are probably no duplicates: low scores only",
    responses=REVIEW_WRITE_RESPONSES,
)
async def keep_new_terms(
    change_set_id: str, body: BulkKeepBody, caller: Caller
) -> CandidateListingBody:
    change_set, project_id = await caller.readable_change_set(change_set_id)
    await caller.require(Action.PROPOSE_CHANGE, project_id)
    await caller.content.bulk_decisions.keep_new(
        change_set,
        expected_head=GitObjectId.parse(body.expected_head),
        candidate_ids=[CandidateId.parse(candidate) for candidate in body.candidate_ids],
        reason=body.reason,
        actor=caller.principal.user_id,
    )
    return CandidateListingBody.of(await caller.content.candidates.list_candidates(change_set))


async def _request(request_id: str, caller: ContentCaller) -> ReviewRequestId:
    """The request, if the caller may comment in its change set's project."""
    request = ReviewRequestId.parse(request_id)
    found = await caller.content.review_requests.find(request)
    _, project_id = await caller.readable_change_set(str(found.change_set_id))
    await caller.require(Action.COMMENT, project_id)
    return request
