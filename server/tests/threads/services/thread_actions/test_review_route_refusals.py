"""Spec: ADR-0026-D6. The review routes decide, merge and fold in the Run's step that decides the
change set, for people who may not read that Run. While the step takes no answer, each gives one
reason, whatever the Run's state; any other failure keeps its own code, and an answer given inside
the Run keeps its text. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final
from uuid import uuid4

import pytest

from dmw.content.project.question_folds import QuestionFold
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.services.reviews.reviews import ReviewService
from dmw.kernel.action_decisions import StepRefusal
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ItemId, ThreadId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.threads import ReviewAnswer
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.persistence.threads import ThreadRepository
from dmw.threads.run_removal.persistence.records import RunRecords
from dmw.threads.services.thread_log.log import ThreadLog
from tests.support import decisions_of
from tests.threads.services.thread_actions.test_change_set_reviews import _answer, _review_waiting
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads.persistence.thread_records import ThreadRecord
    from tests.threads.support import World

    type Refusal = tuple[ErrorCode, str, dict[str, JsonValue]]

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

GONE: Final = ThreadId.generate()
STOPPED: Final = (
    ErrorCode.ILLEGAL_STATE_TRANSITION,
    "The step that decides this change set takes no answer now.",
    {"reason": "step_not_answerable"},
)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _decide(
    world: World, change_set: ChangeSetId, kind: ReviewDecisionKind, head: str, by: UserId
) -> object:
    return await world.threads.change_set_reviews.answer_subject(
        change_set,
        answer=ReviewAnswer(decision=kind, reviewed_head=GitObjectId.parse(head), comment="Seen."),
        client_key=uuid4().hex,  # one for each request, as the routes make it
        actor=by,
    )


async def _refusals(world: World, change_set: ChangeSetId, head: str, by: UserId) -> list[Refusal]:
    """What approving, merging and folding are refused with."""
    fold = world.threads.change_set_reviews.fold_subject(
        change_set,
        fold=QuestionFold(keep=ItemId.generate(), fold=(ItemId.generate(),), question=None),
        reviewed_head=GitObjectId.parse(head),
        comment=None,
        client_key=uuid4().hex,
        actor=by,
    )
    approve = _decide(world, change_set, ReviewDecisionKind.APPROVE, head, by)
    merge = _decide(world, change_set, ReviewDecisionKind.MERGE, head, by)
    refusals: list[Refusal] = []
    for command in (approve, merge, fold):
        with pytest.raises(DmwError) as refused:
            await command
        error = refused.value
        refusals.append((error.code, error.message, dict(error.details)))
    return refusals


async def test_the_routes_give_one_reason(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """For a step that reviews another change set now, and one whose Run is gone or closed; the
    Run's own answer still says which. While it waits, the route's decision counts."""
    loaded, request, reviewed = await _review_waiting(world)
    thread_id, reviews = loaded.thread.thread_id, world.threads.change_set_reviews
    curator, change_set = UserId.generate(), ChangeSetId.parse(reviewed.change_set_id)
    late_by = UserId.generate()
    world.curation.curators.update({curator, late_by})
    # As a rerun leaves it, its subject still naming the step; and with its Run removed.
    for earlier, run in ((ChangeSetId.generate(), thread_id), (ChangeSetId.generate(), GONE)):
        await world.content.review_subjects.claim(earlier, thread_id=run, step_key="review")
        assert await _refusals(world, earlier, reviewed.head, curator) == [STOPPED] * 3
        assert await reviews.subject_refusal(earlier) is StepRefusal.STEP_NOT_ANSWERABLE
    assert await reviews.subject_refusal(change_set) is None, "the step waits"
    assert await _decide(world, change_set, ReviewDecisionKind.APPROVE, reviewed.head, curator)

    decide, closing = ReviewService.decide, []

    async def closed() -> bool | None:
        view = (await world.threads.runner.load(thread_id)).view
        return True if view.state is ThreadState.CLOSED else None

    async def decide_while_closed(self: ReviewService, *args: object, **kwargs: object) -> object:
        recorded = await decide(self, *args, **kwargs)  # type: ignore[arg-type]
        # Its host closes the Run meanwhile; that appends without the runner's lock.
        close = world.threads.hosting.close(thread_id, world.host, actor_administers_project=False)
        closing.append(asyncio.create_task(close))
        await wait_until(closed, f"Thread {thread_id} to be closed", within=10)
        return recorded

    monkeypatch.setattr(ReviewService, "decide", decide_while_closed)
    with pytest.raises(DmwError) as late:
        await _decide(world, change_set, ReviewDecisionKind.APPROVE, reviewed.head, late_by)
    await asyncio.wait_for(closing[0], timeout=10)
    assert (late.value.code, late.value.message, dict(late.value.details)) == STOPPED
    assert await _refusals(world, change_set, reviewed.head, curator) == [STOPPED] * 3
    assert await reviews.subject_refusal(change_set) is StepRefusal.STEP_NOT_ANSWERABLE
    with pytest.raises(DmwError) as inside:
        await _answer(world, loaded, request, ReviewDecisionKind.APPROVE, reviewed.head, by=curator)
    assert inside.value.code is ErrorCode.THREAD_NOT_LIVE
    assert inside.value.message == "The Thread is closed; its review can no longer be answered."


@pytest.mark.parametrize("nth", [1, 2])
async def test_a_run_removed_while_it_is_read_takes_no_answer(
    world: World, monkeypatch: pytest.MonkeyPatch, nth: int
) -> None:
    """At the route's first read of the Run, and at the one the answer is decided on."""
    _, _, reviewed = await _review_waiting(world)
    curator, change_set = UserId.generate(), ChangeSetId.parse(reviewed.change_set_id)
    world.curation.curators.add(curator)
    read, reads = ThreadLog.read_path, []

    async def removed_at_nth(log: ThreadLog, run: ThreadRecord) -> object:
        reads.append(run)
        if len(reads) == nth:
            await RunRecords(world.connection).remove(run.thread_id)
        return await read(log, run)

    monkeypatch.setattr(ThreadLog, "read_path", removed_at_nth)
    with pytest.raises(DmwError) as gone:
        await _decide(world, change_set, ReviewDecisionKind.APPROVE, reviewed.head, curator)
    assert (gone.value.code, gone.value.message, dict(gone.value.details)) == STOPPED
    assert not await decisions_of(world.content, change_set)


async def test_a_storage_failure_keeps_its_code(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _, reviewed = await _review_waiting(world)
    curator, change_set = UserId.generate(), ChangeSetId.parse(reviewed.change_set_id)
    world.curation.curators.add(curator)
    down: Refusal = (ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional storage is down.", {})

    async def unavailable(*_args: object) -> None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional storage is down.")

    with monkeypatch.context() as patch:
        patch.setattr(ThreadRepository, "find", unavailable)
        assert await _refusals(world, change_set, reviewed.head, curator) == [down] * 3
        with pytest.raises(DmwError) as served:
            await world.threads.change_set_reviews.subject_refusal(change_set)
        assert served.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert not await decisions_of(world.content, change_set)
    assert await _decide(world, change_set, ReviewDecisionKind.APPROVE, reviewed.head, curator)
