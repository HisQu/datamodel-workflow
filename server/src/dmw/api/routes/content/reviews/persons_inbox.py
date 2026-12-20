"""What waits for the caller in a project, from modules B and D, and which of their Runs that
makes wait for them by module C's rule (CU-10, ADR-0031 D4; `viewer_waits`). The review inbox
serves it; the one Settle reads it to know whether a Run waits for its host's input.

No `from __future__ import annotations`: FastAPI-facing module, kept like its routes.
"""

from dataclasses import dataclass

from dmw.api.routes.content.dependencies import ContentCaller
from dmw.api.routes.content.reviews.reviews import DEFAULT_PAGE_SIZE
from dmw.api.routes.data.dependencies import DataCaller
from dmw.api.routes.data.knowledge_inbox import (
    KnowledgeInboxBody,
    KnowledgeInboxEntryBody,
    knowledge_inbox,
)
from dmw.content.public.reviews import InboxEntry, ReviewInbox, asked_by_open_runs
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.refs import ResultKey
from dmw.threads import ThreadsModule
from dmw.threads.public.viewer_waits import WaitingWork, runs_waiting


@dataclass(frozen=True, slots=True)
class PersonsInbox:
    reviews: ReviewInbox
    knowledge: KnowledgeInboxBody
    waiting: frozenset[ThreadId]
    """The Runs that wait for the caller (`runs_waiting`)."""


def review_work(entry: InboxEntry) -> WaitingWork:
    """A review by the Run whose step decides it and the Runs it was made in."""
    subject = entry.review.subject
    origin = entry.review.record.origin
    return WaitingWork(
        deciding_run=subject.thread_id if subject is not None else None,
        made_in=tuple(ref.thread_id for ref in origin.thread_entries) if origin else (),
    )


def result_work(entry: KnowledgeInboxEntryBody) -> WaitingWork:
    """A knowledge data result by the Run that made it, the one whose step decides it."""
    return WaitingWork(deciding_run=ResultKey.parse(entry.source).thread_id)


async def persons_inbox(
    caller: ContentCaller,
    data_caller: DataCaller,
    threads: ThreadsModule,
    project: ProjectId,
    *,
    limit: int = DEFAULT_PAGE_SIZE,
) -> PersonsInbox:
    """What waits for the caller, without what a closed Run asks: a closed Run asks no one for
    anything, and Reopen brings it back (the orchestrator, 15 Dec, on Johannes's 1 Dec 13:07
    and 15 Dec words)."""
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
    closed = await threads.reads.closed_among(list(runs))
    knowledge.waiting_for_me = [
        entry
        for entry in knowledge.waiting_for_me
        if ResultKey.parse(entry.source).thread_id not in closed
    ]
    inbox = asked_by_open_runs(inbox, closed)
    work = [
        *(review_work(entry) for entry in (*inbox.waiting_for_me, *inbox.sent_back_to_me)),
        *(result_work(entry) for entry in knowledge.waiting_for_me),
    ]
    return PersonsInbox(reviews=inbox, knowledge=knowledge, waiting=runs_waiting(work))
