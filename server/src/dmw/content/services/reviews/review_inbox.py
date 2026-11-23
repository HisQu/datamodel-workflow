"""The review inbox of one person in one project (curation-ui.md CU-10, Q-124).

Built from the review list (R-9), the review requests and the open candidate proposals;
nothing of its own is stored. Who curates what is module A's answer, passed in as
`coverage_of`, as for the review list.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.reviews.inbox import InboxInputs, ReviewInbox, review_inbox
from dmw.content.reviews.model import ReviewListView
from dmw.content.reviews.rules import every_author
from dmw.content.services.reviews.merge_acknowledgements import open_candidate_count

if TYPE_CHECKING:
    from dmw.content.reviews.model import ReviewListEntry
    from dmw.content.reviews.requests import ReviewRequest
    from dmw.content.reviews.rules import SecondReviewerRequired
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.reviews.review_requests import ReviewRequestService
    from dmw.content.services.reviews.reviews import CoverageOf, ReviewService
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId

RECENTLY_MERGED: Final = 10
"""How many merged change sets the inbox lists."""
OPEN_REQUESTS: Final = 200
"""How many of the caller's open requests the inbox reads, in every project."""


@final
class ReviewInboxService:
    __slots__ = ("_context", "_project_change_sets", "_review_requests", "_reviews")

    def __init__(
        self,
        context: ContentContext,
        *,
        reviews: ReviewService,
        review_requests: ReviewRequestService,
        project_change_sets: ProjectChangeSetService,
    ) -> None:
        self._context = context
        self._reviews = reviews
        self._review_requests = review_requests
        self._project_change_sets = project_change_sets

    async def inbox(
        self,
        project_id: ProjectId,
        *,
        caller: UserId,
        coverage_of: CoverageOf,
        limit: int,
        second_reviewer_required: SecondReviewerRequired = every_author,
    ) -> ReviewInbox:
        reviewed = await self._reviews.list_reviews(
            project_id,
            view=ReviewListView.OPEN,
            caller=caller,
            coverage_of=coverage_of,
            limit=limit,
            second_reviewer_required=second_reviewer_required,
        )
        merged = await self._reviews.list_reviews(
            project_id,
            view=ReviewListView.MERGED,
            caller=caller,
            coverage_of=coverage_of,
            limit=RECENTLY_MERGED,
            second_reviewer_required=second_reviewer_required,
        )
        reviewed = [
            *reviewed,
            *await self._asked_beyond(
                project_id, reviewed, caller, coverage_of, second_reviewer_required
            ),
        ]
        requests: dict[ChangeSetId, list[ReviewRequest]] = {}
        candidates: dict[ChangeSetId, int] = {}
        for entry in reviewed:
            change_set_id = entry.record.change_set_id
            requests[change_set_id] = await self._review_requests.list_for(change_set_id)
            if entry.record.opened_by == caller:
                candidates[change_set_id] = await open_candidate_count(self._context, change_set_id)
        return review_inbox(
            InboxInputs(
                caller=caller,
                reviewed=reviewed,
                merged=merged,
                requests=requests,
                open_candidate_counts=candidates,
            )
        )

    async def _asked_beyond(
        self,
        project_id: ProjectId,
        listed: list[ReviewListEntry],
        caller: UserId,
        coverage_of: CoverageOf,
        second_reviewer_required: SecondReviewerRequired,
    ) -> list[ReviewListEntry]:
        """Change sets of this project someone asked the caller to look at, that the page
        of newest change sets left out: a request always reaches the inbox."""
        shown = {entry.record.change_set_id for entry in listed}
        extra: list[ReviewListEntry] = []
        for change_set_id in dict.fromkeys(
            request.change_set_id
            for request in await self._review_requests.open_to(caller, limit=OPEN_REQUESTS)
        ):
            if change_set_id in shown:
                continue
            record, collection = await self._project_change_sets.project_change_set(change_set_id)
            if collection.project_id != project_id or record.state not in _REVIEWED:
                continue
            extra.append(
                await self._reviews.list_entry(
                    project_id,
                    record,
                    caller,
                    coverage_of,
                    second_reviewer_required=second_reviewer_required,
                )
            )
        return extra


_REVIEWED: Final = frozenset({ChangeSetState.OPEN, ChangeSetState.SENT_BACK})
