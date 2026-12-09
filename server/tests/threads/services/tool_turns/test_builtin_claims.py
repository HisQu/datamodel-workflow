"""Spec: ADR-0026-D5, a built-in turn is claimed with a lease and a fencing token. Two
processes racing for one turn run it once; a process whose lease ran out while it stalled
is taken over, and the effect's owner (module B, for a merge) refuses its stale token even
when the process that took over was refused; a lease that has not run out is never taken
over. Each `world.restarted()` module is a second server process over the same database.
Fictional data only."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest

from dmw.content.public.reviews import ReviewDecisionKind, no_author
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import GitObjectId
from dmw.threads import thread_facts
from dmw.threads.domain.lifecycles import StepProgressState, TurnState
from dmw.threads.domain.tool_turn_entries import ToolRunOutcome, ToolTurnFinishedPayload
from dmw.threads.live.messages import ThreadStateMessage
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.services.tool_turns.builtin_claims import ClaimLost
from dmw.threads.services.tool_turns.builtin_tools import BuiltinToolRunner
from dmw.threads.services.tool_turns.change_set_merges import ChangeSetMerges
from dmw.threads.services.tool_turns.tool_turn_results import ToolTurnResults
from dmw.threads.services.turns.turn_results import EMPTY_USAGE
from tests.support import in_a_team_by_default
from tests.threads.process_support import merge_after_review
from tests.threads.services.thread_actions.test_change_set_reviews import (
    _approve_and_ask_to_merge,
    _review_waiting,
)

if TYPE_CHECKING:
    from dmw.threads import LoadedThread, TurnRecord
    from dmw.threads.domain.turn_entries import ChangeSetResult
    from dmw.threads.services.tool_turns.builtin_claims import BuiltinTurnClaim
    from dmw.threads.services.turns.turn_results import RecordedResult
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

    loaded, request, change_set = await _review_waiting(world, then=merge_after_review)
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

    loaded, request, change_set = await _review_waiting(world, then=merge_after_review)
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
    review = await world.content.reviews.review_view(
        change_set_id, caller_covered=frozenset(), second_reviewer_required=in_a_team_by_default
    )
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
    review = await world.content.reviews.review_view(
        change_set_id, caller_covered=frozenset(), second_reviewer_required=in_a_team_by_default
    )
    assert [d.kind for d in review.decisions].count(ReviewDecisionKind.MERGE) == 1
    assert len(await _merge_results(world, loaded)) == 1
    (taken,) = await _merge_turns(world, loaded)
    assert taken.state is TurnState.COMPLETED
    assert taken.lease_token is not None
    assert taken.lease_token > stalled.token


class _Browser:
    """A followed Thread's live states, as a browser receives them."""

    def __init__(self) -> None:
        self.states: list[ThreadStateMessage] = []

    async def send(self, text: str) -> None:
        message = json.loads(text)
        if message["type"] == "thread_state":
            self.states.append(ThreadStateMessage.model_validate(message))

    async def close(self) -> None:
        """Only a browser that fell behind is closed; this one reads everything."""


async def test_a_claim_and_a_cancel_reach_the_live_state_with_a_newer_revision(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: W-22 (Sol round 1, S2): a built-in turn's claim and a cancel move its record
    with no entry; both are announced, so a browser following the Thread shows them, and
    its live state is never older than an overview read after them."""
    claims: list[BuiltinTurnClaim] = []

    async def stall(runner: BuiltinToolRunner, claim: BuiltinTurnClaim) -> None:
        del runner
        claims.append(claim)

    loaded, request, change_set = await _review_waiting(world, then=merge_after_review)
    thread_id = loaded.thread.thread_id
    browser = _Browser()
    live = world.threads.live
    await live.subscribe(live.open(browser, world.host), thread_id, loaded.path[-1].number)
    with monkeypatch.context() as patch:
        patch.setattr(BuiltinToolRunner, "_run", stall)
        await _approve_and_ask_to_merge(world, loaded, request, change_set)
    (claim,) = claims
    claimed = _open_state(browser)
    await world.threads.conversation.cancel_turn(thread_id, claim.turn.turn_id, world.host)
    overview = thread_facts(await world.threads.reads.overview(thread_id))

    assert (claimed, _open_state(browser)) == ("dispatched", "cancelling")
    assert browser.states[-1].facts.projection.revision == overview.projection.revision


def _open_state(browser: _Browser) -> str | None:
    turn = browser.states[-1].facts.detail.open_turn
    return None if turn is None or turn.state is None else turn.state.value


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
    review = await world.content.reviews.review_view(
        change_set_id, caller_covered=frozenset(), second_reviewer_required=in_a_team_by_default
    )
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
            second_reviewer_required=no_author,
            fence=stalled.token,
        )
    assert stale.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert stale.value.details["reason"] == "stale_fencing_token"


async def test_a_stale_holder_loses_the_result_write_to_the_new_holder(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0026 option A, S2: the stalled holder confirmed its claim, then stalled past its
    lease. Once another process took the turn over, its result write is refused on the
    turn's record, whether it comes before the new holder records or after; only the new
    holder's result is in the log."""
    loaded, change_set, stalled, stalled_runner = await _stalled_merge(world, monkeypatch)
    confirmed = await stalled_runner._claims.confirm(stalled)  # noqa: SLF001 - the holder's own read
    assert confirmed is not None
    stale_run = ToolRunOutcome(
        outcome=TurnOutcome.FAILED,
        outputs={},
        runtime=None,
        memoized=False,
        usage=EMPTY_USAGE,
        provider_contact=ProviderContact.NONE,
        problem=None,
        connector_id=None,
        started_at=None,
        finished_at=None,
        reported_by="server",
        input_files={},
    )
    results = stalled_runner._results  # noqa: SLF001 - the stalled holder's recorder

    world.clock.advance(_lease(world) + timedelta(seconds=1))
    (expired,) = await stalled_runner.expired()
    new_claim = await stalled_runner._claims.take_over(expired)  # noqa: SLF001 - claimed, not yet recovered
    assert new_claim is not None
    with pytest.raises(ClaimLost):
        await results.record(confirmed, stale_run, fence=stalled.token)
    await BuiltinToolRunner._recover(stalled_runner, new_claim)  # noqa: SLF001 - the new holder recovers
    with pytest.raises(ClaimLost):
        await results.record(confirmed, stale_run, fence=stalled.token)

    (finished,) = await _merge_results(world, loaded)
    assert finished.outcome is TurnOutcome.COMPLETED
    change_set_id = ChangeSetId.parse(change_set.change_set_id)
    assert (await world.content.change_sets.change_set(change_set_id)).state is (
        ChangeSetState.MERGED
    )


async def test_a_result_kept_before_a_stop_is_recorded_without_running_again(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0026 option A, S2: the holder kept its result on the turn's record and stopped
    before writing the entries. The process that recovers the turn once its lease ran out
    records that result and does not run the tool again; a kept result is delivered, never
    taken over (the turn-status design, 1 Nov)."""
    loaded, _change_set, claim, runner = await _stalled_merge(world, monkeypatch)
    with monkeypatch.context() as patch:
        patch.setattr(ToolTurnResults, "write_entries", AsyncMock(side_effect=RuntimeError("stop")))
        with pytest.raises(RuntimeError, match="stop"):
            await BuiltinToolRunner._run(runner, claim)  # noqa: SLF001 - the holder runs, then stops
    (kept,) = await _merge_turns(world, loaded)
    assert kept.completion is not None
    assert kept.completion.outcome is TurnOutcome.COMPLETED
    assert await _merge_results(world, loaded) == []

    runs = AsyncMock(side_effect=AssertionError("the merge ran again"))
    world.clock.advance(_lease(world) + timedelta(seconds=1))
    with monkeypatch.context() as patch:
        patch.setattr(ChangeSetMerges, "run", runs)
        other = world.restarted()
        await other.recover()
        await other.runner.recoveries.wait()

    runs.assert_not_called()
    (finished,) = await _merge_results(world, loaded)
    assert finished.outcome is TurnOutcome.COMPLETED
    (turn,) = await _merge_turns(world, loaded)
    assert turn.state is TurnState.COMPLETED
    assert turn.completion is None, "cleared once the result entry is recorded"


async def test_a_kept_result_a_failed_write_left_is_delivered_by_the_next_sweep(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The turn-status design (1 Nov): the maintenance sweep delivers a kept result, so a
    live failure needs no restart, and the Thread goes on from it as after any result: here
    its Workflow, whose last step the merge was, is complete (Sol, turn status, r1 S2)."""
    loaded, _change_set, claim, runner = await _stalled_merge(world, monkeypatch)
    with monkeypatch.context() as patch:
        patch.setattr(ToolTurnResults, "write_entries", AsyncMock(side_effect=RuntimeError("stop")))
        with pytest.raises(RuntimeError, match="stop"):
            await BuiltinToolRunner._run(runner, claim)  # noqa: SLF001 - the holder runs, then stops

    await world.threads.maintenance.sweep()

    (turn,) = await _merge_turns(world, loaded)
    assert (turn.state, turn.completion) == (TurnState.COMPLETED, None)
    workflow = thread_facts(await world.threads.reads.overview(loaded.thread.thread_id))
    assert workflow.projection.workflow is not None
    assert workflow.projection.workflow.completed


@pytest.mark.parametrize("cancelled", [False, True], ids=["holder", "cancelled-holder"])
async def test_a_sweep_leaves_a_kept_result_to_the_delivery_under_way(
    world: World, monkeypatch: pytest.MonkeyPatch, *, cancelled: bool
) -> None:
    """The sweep delivers a kept result a failed write left, never one its holder is still
    writing. Writing a result runs its effects: a save commits its change set there and checks
    it. On b88's trial (Demo 1, 4 Nov) the sweep delivered a save's result while the holder's
    commit was under way; its own commit met the holder's head, so it recorded the turn as
    failed with `content_version_conflict` although the save was made. One writer at a time,
    and the sweep goes on without waiting for it. A holder cancelled meanwhile, as in a
    shutdown, still ends the write it started: its commit may run on in a worker thread
    (Sol r1 S1)."""
    loaded, _change_set, claim, runner = await _stalled_merge(world, monkeypatch)
    write = ToolTurnResults.write_entries
    writers: list[TurnRecord] = []
    writing, release = asyncio.Event(), asyncio.Event()

    async def held_first(
        results: ToolTurnResults, turn: TurnRecord, run: ToolRunOutcome
    ) -> RecordedResult:
        writers.append(turn)
        if len(writers) == 1:
            writing.set()
            await release.wait()
        return await write(results, turn, run)

    with monkeypatch.context() as patch:
        patch.setattr(ToolTurnResults, "write_entries", held_first)
        holder = asyncio.create_task(BuiltinToolRunner._run(runner, claim))  # noqa: SLF001 - the holder
        await asyncio.wait_for(writing.wait(), 10)
        if cancelled:
            holder.cancel()
        await asyncio.wait_for(world.threads.maintenance.sweep(), 10)
        assert len(writers) == 1, "the sweep wrote the result its holder was writing"
        release.set()
        if cancelled:
            with pytest.raises(asyncio.CancelledError):
                await holder
        else:
            await holder

    (finished,) = await _merge_results(world, loaded)
    assert finished.outcome is TurnOutcome.COMPLETED
    (turn,) = await _merge_turns(world, loaded)
    assert (turn.state, turn.completion) == (TurnState.COMPLETED, None)
