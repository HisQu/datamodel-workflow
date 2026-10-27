"""F44: a Thread's place in one person's list moves only along the placement's state
machine, as T3 Code's settle and snooze do; the log wakes snoozes early. The transitions
are pure; the early wake's conditional update runs on the disposable test MongoDB."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.domain.lifecycles import TURN_STATE_MACHINE, TurnEvent, TurnState
from dmw.threads.domain.placements import (
    PlacementEvent,
    PlacementState,
    ThreadActivity,
    active_placement,
    can_settle_or_snooze,
    placed,
    require_idle_for,
)
from dmw.threads.events import ThreadEntryAppended
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.protocol.turns import TurnOutcome
from dmw.threads.services.thread_actions.placements import (
    SnoozeWake,
    ThreadPlacements,
    snooze_wake_of,
)
from tests.content.mongo_support import (
    THREADS_TEST_DATABASE_PREFIX,
    mongo_test_connection,
    mongo_test_settings,
)
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.events import EventBus
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.ports import PersonStepAudience
    from dmw.threads.services.dependencies import ServiceContext

NOW: Final = datetime(2026, 10, 27, 12, 0, tzinfo=UTC)
LATER: Final = NOW + timedelta(hours=3)
ACTIVE: Final = active_placement(ThreadId.generate())
IDLE: Final = ThreadActivity(working=False, asks_for_input=False)
PROJECT: Final = ProjectId.generate()


def test_snoozing_keeps_when_it_began_and_waking_makes_it_active_again() -> None:
    snoozed = placed(ACTIVE, PlacementEvent.SNOOZE, now=NOW, snoozed_until=LATER)
    assert (snoozed.state, snoozed.snoozed_at, snoozed.snoozed_until) == (
        PlacementState.SNOOZED,
        NOW,
        LATER,
    )
    later_again = placed(
        snoozed, PlacementEvent.SNOOZE, now=LATER, snoozed_until=LATER + timedelta(days=1)
    )
    assert later_again.snoozed_at == LATER
    woken = placed(snoozed, PlacementEvent.WAKE, now=LATER, snoozed_until=None)
    assert (woken.state, woken.snoozed_until, woken.returned_at) == (
        PlacementState.ACTIVE,
        None,
        LATER,
    )


def test_settling_ends_a_snooze_and_only_un_settling_brings_it_back() -> None:
    snoozed = placed(ACTIVE, PlacementEvent.SNOOZE, now=NOW, snoozed_until=LATER)
    settled = placed(snoozed, PlacementEvent.SETTLE, now=NOW, snoozed_until=None)
    assert (settled.state, settled.settled_at, settled.snoozed_until) == (
        PlacementState.SETTLED,
        NOW,
        None,
    )
    with pytest.raises(IllegalStateTransitionError):
        placed(settled, PlacementEvent.WAKE, now=NOW, snoozed_until=None)
    back = placed(settled, PlacementEvent.UNSETTLE, now=LATER, snoozed_until=None)
    assert (back.state, back.settled_at, back.returned_at) == (PlacementState.ACTIVE, None, LATER)


@pytest.mark.parametrize(
    ("event", "snoozed_until"),
    [
        (PlacementEvent.SNOOZE, None),
        (PlacementEvent.SNOOZE, NOW),
        (PlacementEvent.SETTLE, LATER),
    ],
)
def test_only_snoozing_takes_a_time_and_it_lies_ahead(
    event: PlacementEvent, snoozed_until: datetime | None
) -> None:
    with pytest.raises(DmwError) as raised:
        placed(ACTIVE, event, now=NOW, snoozed_until=snoozed_until)
    assert raised.value.code is ErrorCode.INVALID_VALUE


def test_the_thread_wakes_a_snooze_early_and_only_the_person_ends_it() -> None:
    """S2 (Sol round 1): an early wake is recorded, so answering the Thread doesn't undo it."""
    snoozed = placed(ACTIVE, PlacementEvent.SNOOZE, now=NOW, snoozed_until=LATER)
    woke = placed(snoozed, PlacementEvent.THREAD_WOKE, now=NOW, snoozed_until=None)
    assert (woke.state, woke.woke_at, woke.snoozed_until) == (PlacementState.WOKE, NOW, LATER)
    assert placed(woke, PlacementEvent.WAKE, now=NOW, snoozed_until=None).state is (
        PlacementState.ACTIVE
    )
    assert placed(woke, PlacementEvent.SETTLE, now=NOW, snoozed_until=None).state is (
        PlacementState.SETTLED
    )
    with pytest.raises(IllegalStateTransitionError):
        placed(ACTIVE, PlacementEvent.THREAD_WOKE, now=NOW, snoozed_until=None)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_log_wakes_every_snooze_that_began_before_it(tmp_path: Path) -> None:
    """Only snoozes begun before the entry wake; a settled placement stays settled."""
    settings = mongo_test_settings(tmp_path, database_prefix=THREADS_TEST_DATABASE_PREFIX)
    async with mongo_test_connection(settings) as connection:
        storage = ThreadsStorage(connection)
        await storage.ensure_ready()
        thread, project = ThreadId.generate(), ProjectId.generate()
        ada, bea, cem, dan = (UserId.generate() for _ in range(4))
        before = placed(
            active_placement(thread), PlacementEvent.SNOOZE, now=NOW, snoozed_until=LATER
        )
        after = placed(
            active_placement(thread),
            PlacementEvent.SNOOZE,
            now=NOW + timedelta(hours=1),
            snoozed_until=LATER,
        )
        settled = placed(
            active_placement(thread), PlacementEvent.SETTLE, now=NOW, snoozed_until=None
        )
        for person, placement in ((ada, before), (bea, after), (cem, settled), (dan, before)):
            await storage.placements.save(person, project, placement)

        asked_at = NOW + timedelta(minutes=30)
        assert sorted(await storage.placements.snoozing(thread, asked_at), key=str) == sorted(
            [ada, dan], key=str
        )
        assert await storage.placements.wake_snoozed(thread, asked_at, only=[dan]) == [dan]
        assert await storage.placements.wake_snoozed(thread, asked_at) == [ada]
        woke = await storage.placements.find(ada, thread)
        assert (woke.state, woke.woke_at) == (PlacementState.WOKE, asked_at)
        assert (await storage.placements.find(bea, thread)).state is PlacementState.SNOOZED
        assert (await storage.placements.find(cem, thread)).state is PlacementState.SETTLED


def test_work_starting_wakes_everyone_and_a_person_step_the_people_it_asks() -> None:
    """Johannes (27 Oct): a snoozed Thread that starts working ends the snooze; a person step
    wakes only the people it asks. A turn's end wakes nothing: its start already did."""
    log = LogBuilder()
    log.started(workflow=True)
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    log.finished(turn, request, outcome=TurnOutcome.FAILED)
    log.human_step("review")
    log.message("A fictional note.")
    assert [snooze_wake_of(entry) for entry in log.entries] == [
        None,
        SnoozeWake.EVERYONE,
        None,
        SnoozeWake.ASKED,
        None,
    ]


def test_pins_follow_t3_code() -> None:
    """Pinning un-settles and ends a snooze; settling unpins; snoozing keeps the pin; a
    settled Thread has no pin to take away; pinning again keeps the first pin time."""
    pinned = placed(ACTIVE, PlacementEvent.PIN, now=NOW, snoozed_until=None)
    assert (pinned.state, pinned.pinned_at) == (PlacementState.ACTIVE, NOW)
    again = placed(pinned, PlacementEvent.PIN, now=LATER, snoozed_until=None)
    assert again.pinned_at == NOW
    snoozed = placed(pinned, PlacementEvent.SNOOZE, now=NOW, snoozed_until=LATER)
    assert (snoozed.state, snoozed.pinned_at) == (PlacementState.SNOOZED, NOW)
    unpinned = placed(snoozed, PlacementEvent.UNPIN, now=NOW, snoozed_until=None)
    assert (unpinned.state, unpinned.pinned_at, unpinned.snoozed_until) == (
        PlacementState.SNOOZED,
        None,
        LATER,
    )
    back = placed(snoozed, PlacementEvent.PIN, now=LATER, snoozed_until=None)
    assert (back.state, back.snoozed_until, back.pinned_at, back.returned_at) == (
        PlacementState.ACTIVE,
        None,
        NOW,
        LATER,
    )
    settled = placed(pinned, PlacementEvent.SETTLE, now=NOW, snoozed_until=None)
    assert (settled.state, settled.pinned_at) == (PlacementState.SETTLED, None)
    with pytest.raises(IllegalStateTransitionError):
        placed(settled, PlacementEvent.UNPIN, now=NOW, snoozed_until=None)
    from_settled = placed(settled, PlacementEvent.PIN, now=LATER, snoozed_until=None)
    assert (from_settled.state, from_settled.pinned_at) == (PlacementState.ACTIVE, LATER)
    require_idle_for(PlacementEvent.PIN, ThreadActivity(working=True, asks_for_input=True))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("entry_kind", "woken_only"),
    [("request", None), ("person_step", frozenset({"bea"}))],
)
async def test_the_log_wakes_everyone_for_work_and_the_asked_for_a_person_step(
    entry_kind: str, woken_only: frozenset[str] | None
) -> None:
    """With module A saying who may answer, a person step wakes only them; work wakes all."""
    people = {"ada": UserId.generate(), "bea": UserId.generate()}
    log = LogBuilder()
    log.started(workflow=True)
    number = (
        log.requested(TurnId.generate(), step_key="annotate")
        if entry_kind == "request"
        else log.human_step("review")
    )
    entry = log.entries[number - 1]
    calls: list[object] = []

    async def find_entry(thread_id: ThreadId, found: int) -> object:
        del thread_id, found
        return SimpleNamespace(entry=lambda: entry, at=entry.at)

    async def snoozing(thread_id: ThreadId, before: datetime) -> list[UserId]:
        del thread_id, before
        return list(people.values())

    async def wake_snoozed(
        thread_id: ThreadId, at: datetime, *, only: frozenset[UserId] | None = None
    ) -> list[UserId]:
        del thread_id, at
        calls.append(only)
        return list(only) if only is not None else list(people.values())

    async def who_may_answer(
        project_id: ProjectId, candidates: object, reviewed_items: object
    ) -> frozenset[UserId]:
        del project_id, candidates
        assert reviewed_items is None, "an ordinary person step asks who may comment"
        return frozenset({people["bea"]})

    async def publish(event: object) -> None:
        del event

    storage = SimpleNamespace(
        entries=SimpleNamespace(find=find_entry),
        placements=SimpleNamespace(snoozing=snoozing, wake_snoozed=wake_snoozed),
    )
    service = ThreadPlacements(
        cast("ServiceContext", SimpleNamespace(storage=storage)),
        cast("EventBus", SimpleNamespace(publish=publish)),
        cast("PersonStepAudience", SimpleNamespace(who_may_answer=who_may_answer)),
    )
    await service.on_entry_appended(
        ThreadEntryAppended(thread_id=log.thread_id, project_id=PROJECT, number=number)
    )
    expected = None if woken_only is None else frozenset(people[name] for name in woken_only)
    assert calls == [expected]


@pytest.mark.parametrize("event", [PlacementEvent.SETTLE, PlacementEvent.SNOOZE])
@pytest.mark.parametrize(
    ("activity", "reason"),
    [
        (ThreadActivity(working=True, asks_for_input=False), "working"),
        (ThreadActivity(working=False, asks_for_input=True), "input"),
    ],
)
def test_a_working_thread_or_one_waiting_for_input_cant_be_settled_or_snoozed(
    event: PlacementEvent, activity: ThreadActivity, reason: str
) -> None:
    """Johannes (27 Oct): working Threads aren't snoozable; T3 Code's server refuses to settle
    or snooze a running Thread or one with a pending question alike."""
    with pytest.raises(DmwError) as raised:
        require_idle_for(event, activity)
    assert (raised.value.code, raised.value.details["reason"]) == (ErrorCode.THREAD_BUSY, reason)
    assert not can_settle_or_snooze(activity)
    for back in (PlacementEvent.UNSETTLE, PlacementEvent.WAKE):
        require_idle_for(back, activity)
    assert can_settle_or_snooze(IDLE)


def _record(thread_id: ThreadId, activity: ThreadActivity) -> ThreadRecord:
    return cast(
        "ThreadRecord",
        SimpleNamespace(thread_id=thread_id, project_id=PROJECT, activity=lambda: activity),
    )


@pytest.mark.asyncio
async def test_the_service_reads_what_the_thread_does_now_and_refuses_before_writing() -> None:
    """Sol S2: the route's record may be older; the service reads the Thread itself. The
    refusal comes first: nothing is stored, and no list is told."""
    stored: list[object] = []
    published: list[object] = []
    thread_id = ThreadId.generate()
    checked_on_access = _record(thread_id, IDLE)
    working_now = _record(thread_id, ThreadActivity(working=True, asks_for_input=False))

    async def find(user_id: UserId, found_thread: ThreadId) -> object:
        del user_id
        return active_placement(found_thread)

    async def find_thread(found_thread: ThreadId) -> ThreadRecord:
        del found_thread
        return working_now

    async def save(*written: object) -> None:
        stored.append(written)

    async def publish(event: object) -> None:
        published.append(event)

    storage = SimpleNamespace(
        placements=SimpleNamespace(find=find, save=save), threads=SimpleNamespace(find=find_thread)
    )
    context = cast("ServiceContext", SimpleNamespace(storage=storage, now=lambda: NOW))
    service = ThreadPlacements(context, cast("EventBus", SimpleNamespace(publish=publish)))
    for event, until in ((PlacementEvent.SNOOZE, LATER), (PlacementEvent.SETTLE, None)):
        with pytest.raises(DmwError) as raised:
            await service.place(UserId.generate(), checked_on_access, event, snoozed_until=until)
        assert raised.value.code is ErrorCode.THREAD_BUSY
    assert (stored, published) == ([], [])


def test_a_step_waiting_for_the_pc_owners_tool_approval_holds_no_turn_so_it_can_be_snoozed() -> (
    None
):
    """T3 Code refuses a snooze while an approval is pending. In DMW the host's connector
    rejects a tool version not yet approved on that PC (`tool_consent_required`, not
    retriable), so the turn ends failed and the Thread waits for a retry with no open turn:
    a snooze is not refused as working (orchestrator's question 4, 27 Oct)."""
    rejected = TURN_STATE_MACHINE.apply(TurnState.DISPATCHED, TurnEvent.REJECTED_FINAL)
    assert (rejected, rejected.is_final) == (TurnState.FAILED, True)
    assert can_settle_or_snooze(IDLE)
