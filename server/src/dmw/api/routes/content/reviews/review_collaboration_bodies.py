"""Request and response bodies of working together in review: the inbox, presence, review
requests and bulk decisions (docs/components/curation-ui.md CU-9, CU-10)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.composition.persons_inbox import result_work, review_work
from dmw.api.knowledge_inbox import KnowledgeInboxBody, KnowledgeInboxEntryBody
from dmw.api.routes.content.reviews.review_bodies import ReviewListEntryBody
from dmw.content.public.reviews import ReviewRequestState
from dmw.threads.public.viewer_waits import set_aside

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.api.composition.persons_inbox import PersonsInbox
    from dmw.content.public.reviews import InboxEntry, ReviewRequest
    from dmw.content.public.services import PresenceView
    from dmw.kernel.ids import ProjectId, ThreadId

MAXIMUM_NOTE_CHARACTERS = 2000
MAXIMUM_UNIT_KEY_CHARACTERS = 4000
MAXIMUM_BULK_SELECTION = 500


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RequestStateChangeBody(_Body):
    state: ReviewRequestState
    actor: str
    at: datetime
    reason: str


class ReviewRequestBody(_Body):
    request_id: str
    change_set_id: str
    asked_by: str
    asked: str
    unit_keys: list[str] = Field(description="Empty: the whole change set.")
    note: str
    state: ReviewRequestState
    at: datetime
    history: list[RequestStateChangeBody]

    @classmethod
    def of(cls, request: ReviewRequest) -> Self:
        return cls(
            request_id=str(request.request_id),
            change_set_id=str(request.change_set_id),
            asked_by=str(request.asked_by),
            asked=str(request.asked),
            unit_keys=list(request.unit_keys),
            note=request.note,
            state=request.state,
            at=request.at,
            history=[
                RequestStateChangeBody(
                    state=change.state, actor=str(change.actor), at=change.at, reason=change.reason
                )
                for change in request.history
            ],
        )


class NewReviewRequestBody(_Body):
    asked: str = Field(description="The user ID of the project member to ask.")
    unit_keys: list[str] = Field(
        default_factory=list,
        max_length=200,
        description="Unit keys of the head to look at; empty for the whole change set.",
    )
    note: str = Field(min_length=1, max_length=MAXIMUM_NOTE_CHARACTERS)


class DeclineReviewRequestBody(_Body):
    reason: str = Field(min_length=1, max_length=MAXIMUM_NOTE_CHARACTERS)


class SentBackBody(_Body):
    actor: str
    at: datetime
    reason: str


class InboxEntryBody(_Body):
    review: ReviewListEntryBody
    to_approve: bool = Field(
        description="The caller curates a touched item and has not approved the shown head."
    )
    requests: list[ReviewRequestBody] = Field(
        description="Waiting for me: open requests to me. My proposals: my open requests."
    )
    open_candidate_count: int = Field(
        description="Possible duplicates that need a resolution before the merge."
    )
    sent_back: SentBackBody | None
    set_aside: bool = Field(
        default=False,
        description="The caller settled the Run whose step decides it: it doesn't count as "
        "waiting for them until that Run asks them again (module C's rule).",
    )
    runs: list[str] = Field(
        default_factory=list,
        description="The Runs it belongs to: the one whose step decides it, then those it "
        "was made in (module C's `WaitingWork`).",
    )

    @classmethod
    def of(
        cls, entry: InboxEntry, project_id: ProjectId, *, settled: Collection[ThreadId] = ()
    ) -> Self:
        sent_back = entry.sent_back
        work = review_work(entry)
        return cls(
            review=ReviewListEntryBody.of(entry.review, project_id),
            to_approve=entry.to_approve,
            requests=[ReviewRequestBody.of(request) for request in entry.requests],
            open_candidate_count=entry.open_candidate_count,
            sent_back=(
                SentBackBody(actor=str(sent_back.actor), at=sent_back.at, reason=sent_back.reason)
                if sent_back is not None
                else None
            ),
            set_aside=set_aside(work, settled),
            runs=[str(run) for run in work.runs],
        )


class InboxBody(_Body):
    knowledge_data: KnowledgeInboxBody = Field(default_factory=KnowledgeInboxBody)
    waiting_for_me: list[InboxEntryBody]
    sent_back_to_me: list[InboxEntryBody]
    my_open_proposals: list[InboxEntryBody]
    recently_merged: list[InboxEntryBody]
    runs_waiting_for_you: list[str] = Field(
        default_factory=list,
        description="The Runs that wait for the caller, by module C's rule: each shows them its "
        "`waited_on_status`.",
    )

    @classmethod
    def of(cls, persons: PersonsInbox, project_id: ProjectId) -> Self:
        inbox = persons.reviews
        settled = persons.settled

        def section(entries: tuple[InboxEntry, ...], *, asks: bool = False) -> list[InboxEntryBody]:
            """`asks`: what waits for the caller, which settling its Run may set aside."""
            return [
                InboxEntryBody.of(entry, project_id, settled=settled if asks else ())
                for entry in entries
            ]

        def result(entry: KnowledgeInboxEntryBody, *, asks: bool) -> KnowledgeInboxEntryBody:
            work = result_work(entry)
            return entry.model_copy(
                update={
                    "set_aside": asks and set_aside(work, settled),
                    "runs": [str(run) for run in work.runs],
                }
            )

        knowledge = persons.knowledge.model_copy(
            update={
                "waiting_for_me": [
                    result(entry, asks=True) for entry in persons.knowledge.waiting_for_me
                ],
                "my_proposals": [
                    result(entry, asks=False) for entry in persons.knowledge.my_proposals
                ],
            }
        )
        return cls(
            knowledge_data=knowledge,
            waiting_for_me=section(inbox.waiting_for_me, asks=True),
            sent_back_to_me=section(inbox.sent_back_to_me, asks=True),
            my_open_proposals=section(inbox.my_open_proposals),
            recently_merged=section(inbox.recently_merged),
            runs_waiting_for_you=sorted(str(run) for run in persons.waiting),
        )


class HeartbeatBody(_Body):
    unit_key: str | None = Field(
        default=None,
        max_length=MAXIMUM_UNIT_KEY_CHARACTERS,
        description="The unit the caller looks at.",
    )


class PresentPersonBody(_Body):
    user_id: str
    unit_key: str | None
    since: datetime


class PresenceBody(_Body):
    head: str = Field(description="The change set's head now; reload if it is not the shown one.")
    activity: str = Field(
        description="Changes with every decision, mark, candidate proposal or review request, "
        "and with the rebuild of the items it keeps up to date at this head."
    )
    present: list[PresentPersonBody] = Field(description="Who has the review open, the caller too.")

    @classmethod
    def of(cls, view: PresenceView, *, rebuild_revision: int | None = None) -> Self:
        """`rebuild_revision`: module C's rebuild at the head (ADR-0044), so a page reloads
        when it starts, moves to another PC or fails without the head moving."""
        return cls(
            head=str(view.head),
            activity=(
                view.activity if rebuild_revision is None else f"{view.activity}.{rebuild_revision}"
            ),
            present=[
                PresentPersonBody(user_id=str(p.user), unit_key=p.unit_key, since=p.since)
                for p in view.present
            ],
        )


class BulkMarkBody(_Body):
    head: str = Field(description="The head the reviewer saw.")
    unit_keys: list[str] = Field(min_length=1, max_length=MAXIMUM_BULK_SELECTION)
    with_findings: bool = Field(
        default=False,
        description="The reviewer confirmed what is open about the chosen units: findings, "
        "open proposals and failing checks, which a mark settles none of (CU-9).",
    )


class BulkKeepBody(_Body):
    expected_head: str
    candidate_ids: list[str] = Field(min_length=1, max_length=MAXIMUM_BULK_SELECTION)
    reason: str = Field(min_length=1, max_length=MAXIMUM_NOTE_CHARACTERS)
