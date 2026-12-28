"""F44: a Thread's place in one person's list moves only along the placement's state
machine, as T3 Code's settle and snooze do; the log wakes snoozes early. The transitions
are pure; the early wake's conditional update runs on the disposable test MongoDB."""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.keyed_locks import KeyedLocks
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.domain.lifecycles import TURN_STATE_MACHINE, ThreadState, TurnEvent, TurnState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.placements import (
    PlacementEvent,
    PlacementState,
    ThreadActivity,
    active_placement,
    activity_of,
    is_idle,
    placed,
    require_placeable,
)
from dmw.threads.events import ApprovedTurnStarted, ThreadEntryAppended, ThreadPlacementChanged
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.persistence.threads import activity_field
from dmw.threads.protocol.turns import TurnOutcome
from dmw.threads.services.run_visibility import RunVisibility
from dmw.threads.services.thread_actions.placements import (
    SnoozeWake,
    ThreadPlacements,
    snooze_wake_of,
)
from tests.content.mongo_support import (
    mongo_test_connection,
    mongo_test_settings,
)
from tests.threads.fictional_threads import NO_SCREENING
from tests.threads.log_builder import OUTLINE, LogBuilder
from tests.threads.services.thread_actions.placement_support import (
    IDLE,
    LATER,
    NOW,
    PROJECT,
    placement_runner,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.events import EventBus
    from dmw.threads.memories.services.step_answers import MemoryStepAnswers
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.ports import PeoplePermissions
    from dmw.threads.services.dependencies import ServiceContext

ACTIVE: Final = active_placement(ThreadId.generate())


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
    """Only snoozes begun before the entry wake, and a settled placement stays settled; a
    person step asked of someone who settled the Thread before it brings it back (Sol, 1 Dec:
    fresh work for them doesn't stay hidden); a settle after the request stays."""
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        storage = ThreadsStorage(connection, NO_SCREENING)
        await storage.ensure_ready()
        thread, project = ThreadId.generate(), ProjectId.generate()
        ada, bea, cem, dan, eve = (UserId.generate() for _ in range(5))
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
        settled_after = placed(
            active_placement(thread),
            PlacementEvent.SETTLE,
            now=NOW + timedelta(hours=1),
            snoozed_until=None,
        )
        placements = (
            (ada, before),
            (bea, after),
            (cem, settled),
            (dan, before),
            (eve, settled_after),
        )
        for person, placement in placements:
            await storage.placements.save(
                person, project, placement, replacing=active_placement(thread)
            )

        asked_at = NOW + timedelta(minutes=30)
        assert sorted(await storage.placements.set_aside(thread, asked_at), key=str) == sorted(
            [ada, cem, dan], key=str
        )
        assert await storage.placements.wake_snoozed(thread, asked_at, only=[dan]) == [dan]
        assert await storage.placements.wake_snoozed(thread, asked_at) == [ada]
        woke = await storage.placements.find(ada, thread)
        assert (woke.state, woke.woke_at) == (PlacementState.WOKE, asked_at)
        assert (await storage.placements.find(bea, thread)).state is PlacementState.SNOOZED
        assert (await storage.placements.find(cem, thread)).state is PlacementState.SETTLED
        assert await storage.placements.return_settled(thread, asked_at, only=[cem, eve]) == [cem]
        back = await storage.placements.find(cem, thread)
        assert (back.state, back.settled_at, back.returned_at) == (
            PlacementState.ACTIVE,
            None,
            asked_at,
        )
        assert (await storage.placements.find(eve, thread)).state is PlacementState.SETTLED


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
    require_placeable(PlacementEvent.PIN, ThreadActivity(working=True, asks_for_input=True))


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

    async def set_aside(thread_id: ThreadId, before: datetime) -> list[UserId]:
        del thread_id, before
        return list(people.values())

    async def wake_snoozed(
        thread_id: ThreadId, at: datetime, *, only: frozenset[UserId] | None = None
    ) -> list[UserId]:
        del thread_id, at
        calls.append(only)
        return list(only) if only is not None else list(people.values())

    async def return_settled(
        thread_id: ThreadId, at: datetime, *, only: frozenset[UserId]
    ) -> list[UserId]:
        del thread_id, at, only
        return []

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
        placements=SimpleNamespace(
            set_aside=set_aside, wake_snoozed=wake_snoozed, return_settled=return_settled
        ),
    )
    context = cast(
        "ServiceContext", SimpleNamespace(storage=storage, runner=placement_runner(view))
    )
    service = ThreadPlacements(
        context,
        RunVisibility(context.storage, None),
        cast("EventBus", SimpleNamespace(publish=publish)),
        permissions=cast("PeoplePermissions", SimpleNamespace(may_comment=may_comment)),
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


def test_a_run_closed_while_its_person_step_waits_asks_no_one_and_is_idle() -> None:
    """Johannes (3 Nov, 18:13 and 21:32): broken Runs are closed and put away. A closed Run's
    guards refuse every answer (`request_audience`), so a request left open when it closed asks
    no one, and the Run is idle: it snoozes and auto-settles like any other; while it is open,
    the request still keeps it from both (F44)."""
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.human_step("review")

    def activity() -> ThreadActivity:
        view = fold_path(log.entries, OUTLINE, first_own_number=1)
        assert view.open_human_step is not None
        return activity_of(view, turn_awaits_approval=False)

    assert not is_idle(activity())
    log.closed()
    assert activity() == IDLE
    require_placeable(PlacementEvent.SNOOZE, activity())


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
    working_now = SimpleNamespace(
        state=ThreadState.LIVE,
        open_turn=SimpleNamespace(turn_id=str(TurnId.generate())),
        open_human_step=None,
    )
    open_turn = SimpleNamespace(awaiting_approval=False)

    async def find_turn(turn_id: TurnId) -> object:
        del turn_id
        return open_turn

    async def find(user_id: UserId, found_thread: ThreadId) -> object:
        del user_id
        return active_placement(found_thread)

    async def save(*written: object, replacing: object) -> bool:
        stored.append((*written, replacing))
        return True

    async def publish(event: object) -> None:
        published.append(event)

    storage = SimpleNamespace(
        placements=SimpleNamespace(find=find, save=save), turns=SimpleNamespace(find=find_turn)
    )
    context = cast(
        "ServiceContext",
        SimpleNamespace(storage=storage, now=lambda: NOW, runner=placement_runner(working_now)),
    )
    service = ThreadPlacements(
        context,
        RunVisibility(context.storage, None),
        cast("EventBus", SimpleNamespace(publish=publish)),
    )
    for event, until in ((PlacementEvent.SNOOZE, LATER), (PlacementEvent.SETTLE, None)):
        with pytest.raises(DmwError) as raised:
            await service.place(UserId.generate(), checked_on_access, event, snoozed_until=until)
        assert raised.value.code is ErrorCode.THREAD_BUSY
    assert (stored, published) == ([], [])
    pinned = await service.place(
        UserId.generate(), checked_on_access, PlacementEvent.PIN, snoozed_until=None
    )
    assert pinned.pinned_at == NOW
    # A turn waiting for its tool's approval on the host's PC is not work (TR-B1-01).
    open_turn.awaiting_approval = True
    snoozed = await service.place(
        UserId.generate(), checked_on_access, PlacementEvent.SNOOZE, snoozed_until=LATER
    )
    assert snoozed.state is PlacementState.SNOOZED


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


def test_a_step_waiting_for_the_pc_owners_tool_approval_is_queued_and_can_be_snoozed() -> None:
    """T3 Code refuses a snooze while an approval is pending; DMW does not (orchestrator's
    question 4, 27 Oct). The host's connector rejects a tool version not yet approved on that
    PC as retriable (`tool_consent_required`, TR-B1-01): the turn goes back to the queue and
    runs once approved, and waiting for that approval is not work."""
    waiting = TURN_STATE_MACHINE.apply(TurnState.DISPATCHED, TurnEvent.REJECTED_RETRIABLE)
    assert (waiting, waiting.is_final) == (TurnState.QUEUED, False)
    assert is_idle(IDLE)


@pytest.mark.asyncio
async def test_an_approved_turn_wakes_the_snoozes_begun_before_it_started_however_late() -> None:
    """Sol r3, r4 (TR-B1-01, F44): the turn's start time is taken under the Thread's lock, so
    a snooze written while it waited began before it and is woken, and a snooze begun after
    it (once the turn ended) stays, however late the wake runs."""
    thread_id = ThreadId.generate()
    started = NOW
    snoozed_at = {UserId.generate(): started - timedelta(seconds=1)}
    newer = UserId.generate()
    snoozed_at[newer] = started + timedelta(seconds=5)
    published: list[object] = []

    async def find_thread(found: ThreadId) -> object:
        del found
        return SimpleNamespace(project_id=PROJECT)

    async def wake_snoozed(woken: ThreadId, at: datetime) -> list[UserId]:
        del woken
        return [person for person, began in snoozed_at.items() if began < at]

    async def publish(event: object) -> None:
        published.append(event)

    storage = SimpleNamespace(
        threads=SimpleNamespace(find=find_thread),
        placements=SimpleNamespace(wake_snoozed=wake_snoozed),
    )
    late = started + timedelta(minutes=1)
    runner = SimpleNamespace(locks=KeyedLocks())
    context = cast(
        "ServiceContext", SimpleNamespace(storage=storage, now=lambda: late, runner=runner)
    )
    service = ThreadPlacements(
        context,
        RunVisibility(context.storage, None),
        cast("EventBus", SimpleNamespace(publish=publish)),
    )
    await service.on_approved_turn_started(ApprovedTurnStarted(thread_id=thread_id, at=started))
    (changed,) = published
    assert isinstance(changed, ThreadPlacementChanged)
    assert newer not in changed.user_ids
    assert len(changed.user_ids) == 1
