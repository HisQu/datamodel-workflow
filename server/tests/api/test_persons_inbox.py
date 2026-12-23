"""Spec: WEB-1 (the orchestrator's brief of 20 Dec) and the orchestrator's rule of 20 Dec: what
waits for a person is read by the one Run it waits in (`waiting_run`): a review by the Run
whose step decides it, else the Run it was made in; a result by the Run that made it.
Stand-ins for the inbox's entries; fictional IDs."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from dmw.api.composition.persons_inbox import result_run, review_run
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef

if TYPE_CHECKING:
    from dmw.api.knowledge_inbox import KnowledgeInboxEntryBody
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


def test_a_review_waits_in_its_deciding_run_else_in_the_run_it_was_made_in() -> None:
    deciding, made_in, other = ThreadId.generate(), ThreadId.generate(), ThreadId.generate()
    assert review_run(_review(deciding, (made_in,))) == deciding
    assert review_run(_review(None, (made_in, made_in))) == made_in
    assert review_run(_review(None, (made_in, other))) is None
    assert review_run(_review(None, None)) is None


def test_a_result_waits_in_the_run_that_made_it() -> None:
    run = ThreadId.generate()
    entry = cast("KnowledgeInboxEntryBody", SimpleNamespace(source=f"{run}#4/r2"))
    assert result_run(entry) == run
