"""Spec: WEB-1 (the orchestrator's brief of 20 Dec): what waits for a person is read by the Runs
it belongs to, as module C's rule takes it (`viewer_waits`): a review by the Run whose step
decides it and the Runs it was made in, a knowledge data result by the Run that made it.
Stand-ins for the inbox's entries; fictional IDs."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from dmw.api.routes.content.reviews.persons_inbox import result_work, review_work
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.public.viewer_waits import WaitingWork

if TYPE_CHECKING:
    from dmw.api.routes.data.knowledge_inbox import KnowledgeInboxEntryBody
    from dmw.content.public.reviews import InboxEntry


def _review(subject: ThreadId | None, made_in: tuple[ThreadId, ...] | None) -> InboxEntry:
    origin = (
        None
        if made_in is None
        else SimpleNamespace(thread_entries=tuple(ThreadEntryRef(run, 3) for run in made_in))
    )
    review = SimpleNamespace(
        subject=SimpleNamespace(thread_id=subject) if subject is not None else None,
        record=SimpleNamespace(origin=origin),
    )
    return cast("InboxEntry", SimpleNamespace(review=review))


def test_a_review_belongs_to_its_deciding_run_and_the_runs_it_was_made_in() -> None:
    deciding, made_in = ThreadId.generate(), ThreadId.generate()
    assert review_work(_review(deciding, (made_in,))) == WaitingWork(
        deciding_run=deciding, made_in=(made_in,)
    )
    assert review_work(_review(None, None)) == WaitingWork(deciding_run=None)


def test_a_result_belongs_to_the_run_that_made_it() -> None:
    run = ThreadId.generate()
    entry = cast("KnowledgeInboxEntryBody", SimpleNamespace(source=f"{run}#4/r2"))
    assert result_work(entry) == WaitingWork(deciding_run=run)
