"""Spec: ADR-0026, option A. Module B keeps a curator's decision under its Thread answer's
key and leaves the answer and each outcome in the change set's outbox until module C has
them in its Threads. A stop between B's write and C's entry loses neither: the outbox sweep,
which every process runs at startup and each maintenance round, writes them, each once.
Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest

from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetEvent
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.services.thread_actions.change_set_reviews import ChangeSetReviewAnswers
from dmw.threads.services.thread_actions.review_outcomes import ReviewOutcomes
from tests.support import in_a_team_by_default
from tests.threads.services.thread_actions.test_change_set_reviews import (
    _answer,
    _notices,
    _review_waiting,
)

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def test_an_answer_lost_after_b_decided_is_written_by_the_sweep_once(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The process stops after B recorded the approval, before the Thread's answer."""
    loaded, request, change_set = await _review_waiting(world)
    change_set_id = ChangeSetId.parse(change_set.change_set_id)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    with monkeypatch.context() as patch:
        patch.setattr(
            ChangeSetReviewAnswers, "_append_answer", AsyncMock(side_effect=RuntimeError("stop"))
        )
        with pytest.raises(RuntimeError, match="stop"):
            await _answer(
                world, loaded, request, ReviewDecisionKind.APPROVE, change_set.head, by=curator
            )
    record = await world.content.change_sets.change_set(change_set_id)
    (answer_key,) = record.undelivered_answers

    await world.threads.review_outcomes.sweep()

    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    (answer,) = [e for e in entries if isinstance(e.payload, HumanInputPayload)]
    assert isinstance(answer.payload, HumanInputPayload)
    assert answer.payload.review is not None
    assert answer.payload.review.decision is ReviewDecisionKind.APPROVE
    assert answer.payload.answers_entry == request
    assert answer.author.model_dump().get("user_id") == str(curator)
    assert (await world.content.change_sets.change_set(change_set_id)).undelivered_answers == ()

    # The curator's client repeats the answer: it finds the entry; B decided once.
    await _answer(world, loaded, request, ReviewDecisionKind.APPROVE, change_set.head, by=curator)
    review = await world.content.reviews.review_view(
        change_set_id, caller_covered=frozenset(), second_reviewer_required=in_a_team_by_default
    )
    assert [d.answer_key for d in review.decisions] == [answer_key]


async def test_a_notice_lost_at_a_stop_is_written_by_the_next_sweep(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0026-D4: the outcome waits in B's outbox, with no restart needed."""

    async def lost(outcomes: ReviewOutcomes, change_set_id: object) -> None:
        del outcomes, change_set_id  # the process stops before the notice is written

    loaded, request, change_set = await _review_waiting(world)
    change_set_id = ChangeSetId.parse(change_set.change_set_id)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    with monkeypatch.context() as patch:
        patch.setattr(ReviewOutcomes, "note", lost)
        await _answer(
            world,
            loaded,
            request,
            ReviewDecisionKind.SCRAP,
            change_set.head,
            by=curator,
            comment="Superseded by a fictional rewrite.",
        )
    record = await world.content.change_sets.change_set(change_set_id)
    assert len(record.undelivered_outcomes) == 1
    assert record.undelivered_answers == (), "the answer is in the Thread"

    other_process = world.restarted()
    await other_process.review_outcomes.sweep()
    await other_process.review_outcomes.sweep()

    (notice,) = await _notices(world, loaded)
    assert notice.outcome is ChangeSetEvent.SCRAP
    assert (await world.content.change_sets.change_set(change_set_id)).undelivered_outcomes == ()


async def test_an_answer_the_sweep_wrote_first_is_the_live_callers_answer(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another process's sweep delivers the send-back between B's decision and the live
    caller's append: the caller gets that entry, not a refusal for a step that moved on."""
    loaded, request, change_set = await _review_waiting(world)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    other_process = world.restarted()
    decide = ChangeSetReviewAnswers._decide  # noqa: SLF001 - the moment after B decided

    async def decided_then_swept(self: ChangeSetReviewAnswers, *args: object) -> None:
        await decide(self, *args)  # type: ignore[arg-type]
        await other_process.review_outcomes.sweep()

    monkeypatch.setattr(ChangeSetReviewAnswers, "_decide", decided_then_swept)
    answered = await _answer(
        world,
        loaded,
        request,
        ReviewDecisionKind.REQUEST_CHANGES,
        change_set.head,
        by=curator,
        comment="Fictional: rename it.",
    )

    assert answered.review is not None
    assert answered.review.decision is ReviewDecisionKind.REQUEST_CHANGES
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    assert len([e for e in entries if isinstance(e.payload, HumanInputPayload)]) == 1
