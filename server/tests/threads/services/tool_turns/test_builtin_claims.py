"""Spec: ADR-0026-D5, a built-in turn is claimed with a lease and a fencing token. Two
processes racing for one turn run it once; a process whose lease ran out while it stalled
is taken over, and the effect's owner (module B, for a merge) refuses its stale token even
when the process that took over was refused; a lease that has not run out is never taken
over. Each `world.restarted()` module is a second server process over the same database.
Fictional data only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import GitObjectId
from dmw.threads.domain.lifecycles import StepProgressState, TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.services.tool_turns.builtin_tools import BuiltinToolRunner
from tests.threads.services.thread_actions.test_change_set_reviews import (
    _approve_and_ask_to_merge,
    _review_waiting,
)

if TYPE_CHECKING:
    from dmw.threads import LoadedThread, TurnRecord
    from dmw.threads.domain.turn_entries import ChangeSetResult
    from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaim
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _lease(world: World) -> timedelta:
    return timedelta(seconds=world.dmw_settings.threads.tools.builtin_lease_seconds)


async def _merge_turns(world: World, loaded: LoadedThread) -> list[TurnRecord]:
    return [
        turn
        for turn in await world.threads.storage.turns.list_of_thread(
            loaded.thread.thread_id, list(TurnState)
        )
        if turn.runs_on_server and turn.request_entry > loaded.path[-1].number
    ]


async def _merge_results(world: World, loaded: LoadedThread) -> list[ToolTurnFinishedPayload]:
    merge_turns = {str(turn.turn_id) for turn in await _merge_turns(world, loaded)}
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    return [
        entry.payload
        for entry in entries
        if isinstance(entry.payload, ToolTurnFinishedPayload)
        and entry.payload.turn_id in merge_turns
    ]


async def _stalled_merge(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> tuple[LoadedThread, ChangeSetResult, BuiltinTurnClaim, BuiltinToolRunner]:
    """The curators ask to merge; the process claims the merge turn and stalls before it
    runs it: its claim, and its runner to resume it with."""
    stalled: list[tuple[BuiltinToolRunner, BuiltinTurnClaim]] = []

    async def stall(runner: BuiltinToolRunner, claim: BuiltinTurnClaim) -> None:
        stalled.append((runner, claim))

    loaded, request, change_set = await _review_waiting(world, then_merge=True)
    with monkeypatch.context() as patch:
        patch.setattr(BuiltinToolRunner, "_run", stall)
        await _approve_and_ask_to_merge(world, loaded, request, change_set)
    ((runner, claim),) = stalled
    assert claim.turn.state is TurnState.DISPATCHED
    assert claim.turn.lease_token == claim.token
    return loaded, change_set, claim, runner


async def test_two_processes_racing_for_a_queued_merge_turn_run_it_once(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def leave_queued(runner: BuiltinToolRunner, thread_id: object) -> bool:
        del runner, thread_id
        return False

    loaded, request, change_set = await _review_waiting(world, then_merge=True)
    with monkeypatch.context() as patch:
        patch.setattr(BuiltinToolRunner, "run_queued", leave_queued)
        await _approve_and_ask_to_merge(world, loaded, request, change_set)
    (queued,) = await _merge_turns(world, loaded)
    assert queued.state is TurnState.QUEUED

    other = world.restarted()
    await asyncio.gather(
        world.threads.runner.advance(loaded.thread.thread_id),
        other.runner.advance(loaded.thread.thread_id),
    )

    change_set_id = ChangeSetId.parse(change_set.change_set_id)
    assert (await world.content.change_sets.change_set(change_set_id)).state is (
        ChangeSetState.MERGED
    )
    review = await world.content.reviews.review_view(change_set_id, caller_covered=frozenset())
    assert [d.kind for d in review.decisions].count(ReviewDecisionKind.MERGE) == 1
    (finished,) = await _merge_results(world, loaded)
    assert finished.turn_id == str(queued.turn_id)
    (turn,) = await _merge_turns(world, loaded)
    assert turn.state is TurnState.COMPLETED
    assert turn.lease_token is not None


async def test_a_stalled_merge_is_taken_over_only_after_its_lease_runs_out(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """At startup and at each sweep: a lease still running is left to its holder; once it
    has run out, one of two racing processes takes the turn over with a newer token, and
    B's recorded merge decision makes the merge happen once."""
    loaded, change_set, stalled, _runner = await _stalled_merge(world, monkeypatch)
    change_set_id = ChangeSetId.parse(change_set.change_set_id)

    restarted = world.restarted()
    await restarted.recover()
    await restarted.runner.recoveries.wait()
    assert (await world.content.change_sets.change_set(change_set_id)).state is (
        ChangeSetState.OPEN
    ), "the lease has not run out: no takeover"
    (waiting,) = await _merge_turns(world, loaded)
    assert waiting.state is TurnState.DISPATCHED
    assert waiting.lease_token == stalled.token

    world.clock.advance(_lease(world) + timedelta(seconds=1))
    other = world.restarted()
    await asyncio.gather(
        restarted.runner.take_over_server_turns(), other.runner.take_over_server_turns()
    )
    await asyncio.gather(restarted.runner.recoveries.wait(), other.runner.recoveries.wait())

    assert (await world.content.change_sets.change_set(change_set_id)).state is (
        ChangeSetState.MERGED
    )
    after = await restarted.runner.load(loaded.thread.thread_id)
    assert after.view.step_progress["merge"].state is StepProgressState.DONE
    review = await world.content.reviews.review_view(change_set_id, caller_covered=frozenset())
    assert [d.kind for d in review.decisions].count(ReviewDecisionKind.MERGE) == 1
    assert len(await _merge_results(world, loaded)) == 1
    (taken,) = await _merge_turns(world, loaded)
    assert taken.state is TurnState.COMPLETED
    assert taken.lease_token is not None
    assert taken.lease_token > stalled.token


async def test_a_built_in_turn_cancelled_while_it_runs_still_finishes(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A cancel does not take the claim away: the holder finishes the turn and records it."""
    loaded, change_set, claim, runner = await _stalled_merge(world, monkeypatch)
    await world.threads.conversation.cancel_turn(
        loaded.thread.thread_id, claim.turn.turn_id, world.host
    )

    await BuiltinToolRunner._run(runner, claim)  # noqa: SLF001 - the holder goes on

    (turn,) = await _merge_turns(world, loaded)
    assert turn.state is TurnState.COMPLETED
    assert len(await _merge_results(world, loaded)) == 1
    change_set_id = ChangeSetId.parse(change_set.change_set_id)
    assert (await world.content.change_sets.change_set(change_set_id)).state is (
        ChangeSetState.MERGED
    )


async def test_a_stale_holder_is_refused_after_the_new_holder_was_refused(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The curator who asked loses their standing while the merge turn's holder stalls. The
    process that takes the turn over is refused and records that. When the stalled holder
    resumes with the authority it checked earlier, module B refuses its stale token and it
    records nothing: the change set stays open and the Thread keeps the new holder's
    result."""
    loaded, change_set, stalled, stalled_runner = await _stalled_merge(world, monkeypatch)
    change_set_id = ChangeSetId.parse(change_set.change_set_id)
    curators = set(world.curation.curators)
    world.curation.curators.clear()

    world.clock.advance(_lease(world) + timedelta(seconds=1))
    taking_over = world.restarted()
    await taking_over.runner.take_over_server_turns()
    await taking_over.runner.recoveries.wait()
    (refused,) = await _merge_results(world, loaded)
    assert refused.problem is not None
    assert refused.problem.code == ErrorCode.PERMISSION_DENIED.identifier

    world.curation.curators.update(curators)
    await BuiltinToolRunner._run(stalled_runner, stalled)  # noqa: SLF001 - the stalled holder resumes

    assert (await world.content.change_sets.change_set(change_set_id)).state is (
        ChangeSetState.OPEN
    )
    review = await world.content.reviews.review_view(change_set_id, caller_covered=frozenset())
    assert ReviewDecisionKind.MERGE not in [d.kind for d in review.decisions]
    assert await _merge_results(world, loaded) == [refused], "the stale holder wrote nothing"
    (turn,) = await _merge_turns(world, loaded)
    assert turn.state is TurnState.FAILED

    # The owner's own guard, at the merge itself: B refuses the stale token there too.
    with pytest.raises(DmwError) as stale:
        await world.content.reviews.merge(
            change_set_id,
            reviewed_head=GitObjectId.parse(change_set.head),
            covered_items=frozenset(),
            acknowledgement=None,
            reason="Fictional late merge.",
            actor=next(iter(curators)),
            second_reviewer_required=False,
            fence=stalled.token,
        )
    assert stale.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert stale.value.details["reason"] == "stale_fencing_token"
