"""F44: a Thread's place in one person's list moves only along the placement's state
machine, as T3 Code's settle and snooze do; the log wakes snoozes early. The transitions
are pure; the early wake's conditional update runs on the disposable test MongoDB."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.domain.lifecycles import TURN_STATE_MACHINE, ThreadState, TurnEvent, TurnState
from dmw.threads.domain.placements import (
    MAXIMUM_PIN_ORDER,
    PinOrderEntry,
    PlacementEvent,
    PlacementState,
    ThreadActivity,
    active_placement,
    can_settle_or_snooze,
    checked_pin_order,
    listed_placements,
    pin_order_entries,
    placed,
    require_idle_for,
)
from dmw.threads.events import ThreadEntryAppended
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.persistence.threads import activity_field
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
    from collections.abc import AsyncIterator, Sequence
    from pathlib import Path

    from dmw.kernel.events import EventBus
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.memories.services.step_answers import MemoryStepAnswers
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
    # Sol S2: a woken Thread stays Woke when pinned; only opening it ends the badge.
    woke = placed(snoozed, PlacementEvent.THREAD_WOKE, now=NOW, snoozed_until=None)
    pinned_woke = placed(woke, PlacementEvent.PIN, now=LATER, snoozed_until=None)
    assert (pinned_woke.state, pinned_woke.woke_at) == (PlacementState.WOKE, NOW)
    require_idle_for(PlacementEvent.PIN, ThreadActivity(working=True, asks_for_input=True))


def _runner(view: object) -> SimpleNamespace:
    """Module C's runner as the service uses it: the Thread's lock and its folded log."""

    @asynccontextmanager
    async def held(thread_id: ThreadId) -> AsyncIterator[None]:
        del thread_id
        yield

    async def load(thread_id: ThreadId) -> object:
        del thread_id
        return SimpleNamespace(view=view)

    return SimpleNamespace(locks=SimpleNamespace(held=held), load=load)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("case", "woken_only"),
    [
        ("work", None),
        ("live", frozenset({"ada", "bea"})),
        ("saved", frozenset({"ada"})),
        ("closed", "nothing"),
        ("memory", frozenset({"cem"})),
    ],
)
async def test_the_log_wakes_everyone_for_work_and_the_asked_for_a_person_step(
    case: str, woken_only: frozenset[str] | str | None
) -> None:
    """Sol S1: a person step asks whoever its answer is checked against: while live, those
    who may comment; while saved, only the host; nobody once closed; for a memory review,
    whoever may confirm or discard it. Work wakes everyone."""
    people = {"ada": UserId.generate(), "bea": UserId.generate(), "cem": UserId.generate()}
    log = LogBuilder()
    log.started(workflow=True)
    number = (
        log.requested(TurnId.generate(), step_key="annotate")
        if case == "work"
        else log.human_step("review")
    )
    entry = log.entries[number - 1]
    if case == "memory":
        payload = entry.payload.model_copy(update={"response": {"kind": "review_memory"}})
        entry = entry.model_copy(update={"payload": payload})
    state = {"saved": ThreadState.SAVED, "closed": ThreadState.CLOSED}.get(case, ThreadState.LIVE)
    view = SimpleNamespace(state=state, host=str(people["ada"]))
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

    async def may_comment(project_id: ProjectId, candidates: object) -> frozenset[UserId]:
        """Everyone but cem may comment in the project."""
        del project_id
        return frozenset(cast("list[UserId]", candidates)) - {people["cem"]}

    async def reviewers_among(project_id: ProjectId, request: object, candidates: object) -> object:
        del project_id, request, candidates
        return frozenset({people["cem"]})

    async def publish(event: object) -> None:
        del event

    storage = SimpleNamespace(
        entries=SimpleNamespace(find=find_entry),
        placements=SimpleNamespace(snoozing=snoozing, wake_snoozed=wake_snoozed),
    )
    service = ThreadPlacements(
        cast("ServiceContext", SimpleNamespace(storage=storage, runner=_runner(view))),
        cast("EventBus", SimpleNamespace(publish=publish)),
        audience=cast("PersonStepAudience", SimpleNamespace(may_comment=may_comment)),
        memory_answers=cast("MemoryStepAnswers", SimpleNamespace(reviewers_among=reviewers_among)),
    )
    await service.on_entry_appended(
        ThreadEntryAppended(thread_id=log.thread_id, project_id=PROJECT, number=number)
    )
    if woken_only == "nothing":
        assert calls == []
    else:
        expected = (
            None
            if woken_only is None
            else frozenset(people[name] for name in cast("frozenset[str]", woken_only))
        )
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
    for back in (PlacementEvent.UNSETTLE, PlacementEvent.WAKE, PlacementEvent.PIN):
        require_idle_for(back, activity)
    assert can_settle_or_snooze(IDLE)


@pytest.mark.asyncio
async def test_the_service_decides_from_the_folded_log_under_the_threads_lock() -> None:
    """Sol S2 and S4: the route's record may be older; the service reads the folded log under
    the lock work is requested under. The refusal comes first: nothing is stored, no list is
    told; pinning a working Thread still works."""
    stored: list[object] = []
    published: list[object] = []
    thread_id = ThreadId.generate()
    checked_on_access = cast(
        "ThreadRecord", SimpleNamespace(thread_id=thread_id, project_id=PROJECT)
    )
    working_now = SimpleNamespace(open_turn=object(), open_human_step=None)

    async def find(user_id: UserId, found_thread: ThreadId) -> object:
        del user_id
        return active_placement(found_thread)

    async def save(*written: object) -> None:
        stored.append(written)

    async def publish(event: object) -> None:
        published.append(event)

    storage = SimpleNamespace(placements=SimpleNamespace(find=find, save=save))
    context = cast(
        "ServiceContext",
        SimpleNamespace(storage=storage, now=lambda: NOW, runner=_runner(working_now)),
    )
    service = ThreadPlacements(context, cast("EventBus", SimpleNamespace(publish=publish)))
    for event, until in ((PlacementEvent.SNOOZE, LATER), (PlacementEvent.SETTLE, None)):
        with pytest.raises(DmwError) as raised:
            await service.place(UserId.generate(), checked_on_access, event, snoozed_until=until)
        assert raised.value.code is ErrorCode.THREAD_BUSY
    assert (stored, published) == ([], [])
    pinned = await service.place(
        UserId.generate(), checked_on_access, PlacementEvent.PIN, snoozed_until=None
    )
    assert pinned.pinned_at == NOW


def test_an_entry_moves_the_activity_time_of_its_kind() -> None:
    """Sol S3: T3 Code orders by runs and by what a person wrote, not by any entry."""
    log = LogBuilder()
    log.started(workflow=True)
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    log.finished(turn, request)
    log.message("A fictional note.")
    log.problem("fictional")
    assert [activity_field(entry) for entry in log.entries] == [
        None,
        "latest_turn_requested_at",
        "latest_turn_finished_at",
        "latest_person_written_at",
        None,
    ]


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


def test_a_pin_takes_its_place_only_from_an_entry_for_its_current_pin() -> None:
    """T3 Code's pinOrderKey, with Sol (27 Oct): an entry names the pin it orders, by when that
    pin began. A settled Thread, a pin missing from the order, and a Thread pinned again since
    the entry was written take no place."""
    first, second, settled, unordered, again = (ThreadId.generate() for _ in range(5))
    pin = PlacementEvent.PIN
    pinned = {
        thread: placed(active_placement(thread), pin, now=NOW, snoozed_until=None)
        for thread in (first, second, settled, unordered, again)
    }
    entries = pin_order_entries([again, settled, second, first], list(pinned.values()))
    settled_now = placed(pinned[settled], PlacementEvent.SETTLE, now=LATER, snoozed_until=None)
    unpinned = placed(pinned[again], PlacementEvent.UNPIN, now=LATER, snoozed_until=None)
    pinned_again = placed(unpinned, pin, now=LATER, snoozed_until=None)
    listed = listed_placements(
        [pinned[first], pinned[second], settled_now, pinned[unordered], pinned_again], entries
    )
    assert [(entry.placement.thread_id, entry.pin_rank) for entry in listed] == [
        (first, 3),
        (second, 2),
        (settled, None),
        (unordered, None),
        (again, None),
    ]
    # A Thread not pinned when the order is written gets no entry at all.
    assert pin_order_entries([settled, first], [settled_now]) == ()


def test_a_pin_order_names_each_thread_once() -> None:
    order = [ThreadId.generate() for _ in range(3)]
    assert checked_pin_order(order) == tuple(order)
    too_many = [ThreadId.generate() for _ in range(MAXIMUM_PIN_ORDER + 1)]
    for refused in ([order[0], order[0]], too_many):
        with pytest.raises(DmwError) as raised:
            checked_pin_order(refused)
        assert raised.value.code is ErrorCode.INVALID_VALUE


class _PinStorage:
    """One person's placements and pin order in memory, with the repositories' methods the
    service calls; `order_writes` counts writes to the order record."""

    def __init__(self) -> None:
        self.placements: dict[ThreadId, ThreadPlacement] = {}
        self.order: list[PinOrderEntry] = []
        self.order_writes = 0

    async def find(self, user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
        del user_id
        return self.placements.get(thread_id, active_placement(thread_id))

    async def save(
        self, user_id: UserId, project_id: ProjectId, placement: ThreadPlacement
    ) -> None:
        del user_id, project_id
        self.placements[placement.thread_id] = placement

    async def of_project(self, user_id: UserId, project_id: ProjectId) -> list[ThreadPlacement]:
        del user_id, project_id
        return list(self.placements.values())

    async def find_order(self, user_id: UserId, project_id: ProjectId) -> list[PinOrderEntry]:
        del user_id, project_id
        return list(self.order)

    async def save_order(
        self, user_id: UserId, project_id: ProjectId, entries: Sequence[PinOrderEntry]
    ) -> None:
        del user_id, project_id
        self.order = list(entries)
        self.order_writes += 1


def _pin_service(memory: _PinStorage, clock: list[datetime]) -> ThreadPlacements:
    async def publish(event: object) -> None:
        del event

    storage = SimpleNamespace(
        placements=SimpleNamespace(
            find=memory.find, save=memory.save, of_project=memory.of_project
        ),
        pin_orders=SimpleNamespace(find=memory.find_order, save=memory.save_order),
    )
    context = SimpleNamespace(
        storage=storage, now=lambda: clock[0], runner=_runner(SimpleNamespace())
    )
    return ThreadPlacements(
        cast("ServiceContext", context), cast("EventBus", SimpleNamespace(publish=publish))
    )


def _records(*threads: ThreadId) -> dict[ThreadId, ThreadRecord]:
    return {
        thread: cast("ThreadRecord", SimpleNamespace(thread_id=thread, project_id=PROJECT))
        for thread in threads
    }


async def _ranks(service: ThreadPlacements, user: UserId) -> dict[ThreadId, int | None]:
    return {
        listed.placement.thread_id: listed.pin_rank
        for listed in await service.of_project(user, PROJECT)
    }


@pytest.mark.asyncio
async def test_unpinning_writes_nothing_to_the_order_so_a_newer_order_stays() -> None:
    """Sol P1 (27 Oct): a cleanup of the order after an unpin, landing late, erased the order
    sent after the Thread was pinned again. Unpinning now leaves the order record alone; the
    entry for the old pin is simply ignored."""
    memory, clock = _PinStorage(), [NOW]
    service = _pin_service(memory, clock)
    user, a, b = UserId.generate(), ThreadId.generate(), ThreadId.generate()
    records = _records(a, b)
    for thread in (a, b):
        await service.place(user, records[thread], PlacementEvent.PIN, snoozed_until=None)
    await service.order_pins(user, PROJECT, [b, a])
    clock[0] = NOW + timedelta(minutes=1)
    await service.place(user, records[a], PlacementEvent.UNPIN, snoozed_until=None)
    assert memory.order_writes == 1, "unpinning doesn't touch the order"
    clock[0] = NOW + timedelta(minutes=2)
    await service.place(user, records[a], PlacementEvent.PIN, snoozed_until=None)
    assert await _ranks(service, user) == {a: None, b: 0}, "pinned again, it starts with no place"
    await service.order_pins(user, PROJECT, [a, b])
    assert await _ranks(service, user) == {a: 0, b: 1}


@pytest.mark.asyncio
async def test_a_stale_order_gives_no_place_to_a_pin_made_after_it() -> None:
    """Sol P2 (27 Oct): an order sent from a stale tab after an unpin restored the old place
    when the Thread was pinned again. Its entry named no current pin, so it is left out."""
    memory, clock = _PinStorage(), [NOW]
    service = _pin_service(memory, clock)
    user, a, b = UserId.generate(), ThreadId.generate(), ThreadId.generate()
    records = _records(a, b)
    for thread in (a, b):
        await service.place(user, records[thread], PlacementEvent.PIN, snoozed_until=None)
    clock[0] = NOW + timedelta(minutes=1)
    await service.place(user, records[a], PlacementEvent.UNPIN, snoozed_until=None)
    # Sent from a tab that still shows the Thread pinned.
    await service.order_pins(user, PROJECT, [a, b])
    clock[0] = NOW + timedelta(minutes=2)
    await service.place(user, records[a], PlacementEvent.PIN, snoozed_until=None)
    assert await _ranks(service, user) == {a: None, b: 0}


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_two_pin_orders_sent_at_once_end_as_one_of_them(tmp_path: Path) -> None:
    """Sol (27 Oct): per-pin writes of two orders sent at once could end as neither. The order is
    one record written whole: one of them wins entirely, each entry with its pin."""
    settings = mongo_test_settings(tmp_path, database_prefix=THREADS_TEST_DATABASE_PREFIX)
    async with mongo_test_connection(settings) as connection:
        storage = ThreadsStorage(connection)
        await storage.ensure_ready()
        ada, bea = UserId.generate(), UserId.generate()
        for _ in range(3):
            pin = placed(
                active_placement(ThreadId.generate()),
                PlacementEvent.PIN,
                now=NOW,
                snoozed_until=None,
            )
            await storage.placements.save(ada, PROJECT, pin)
        stored = await storage.placements.of_project(ada, PROJECT)
        a, b, c = (placement.thread_id for placement in stored)
        forwards = pin_order_entries([a, b, c], stored)
        backwards = pin_order_entries([c, b, a], stored)
        await asyncio.gather(
            storage.pin_orders.save(ada, PROJECT, forwards),
            storage.pin_orders.save(ada, PROJECT, backwards),
        )
        found = tuple(await storage.pin_orders.find(ada, PROJECT))
        assert found in (forwards, backwards)
        listed = listed_placements(stored, found)
        assert {entry.pin_rank for entry in listed} == {0, 1, 2}, "the stored pins match"
        assert await storage.pin_orders.find(bea, PROJECT) == []
