"""F44 with Johannes (27 Oct, 1 Dec 13:15): what a person may settle or snooze, by what the
Thread does now. A working Thread neither; one waiting for a person's input may be settled,
which takes it out of the person's list only, and not snoozed."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.placements import (
    PERSON_PLACEMENT_EVENTS,
    PlacementEvent,
    PlacementState,
    ThreadActivity,
    active_placement,
    can_settle,
    is_idle,
    placed,
    require_placeable,
)
from dmw.threads.services.run_visibility import RunVisibility
from dmw.threads.services.thread_actions.placements import ThreadPlacements
from tests.threads.services.thread_actions.placement_support import (
    IDLE,
    LATER,
    NOW,
    PROJECT,
    placement_runner,
)

if TYPE_CHECKING:
    from dmw.kernel.events import EventBus
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext

WORKING: Final = ThreadActivity(working=True, asks_for_input=False)
WAITING_FOR_INPUT: Final = ThreadActivity(working=False, asks_for_input=True)


@pytest.mark.parametrize(
    ("event", "activity", "reason"),
    [
        (PlacementEvent.SETTLE, WORKING, "working"),
        (PlacementEvent.SNOOZE, WORKING, "working"),
        (PlacementEvent.SNOOZE, WAITING_FOR_INPUT, "input"),
    ],
)
def test_a_working_thread_cant_be_settled_or_snoozed_nor_one_waiting_for_input_snoozed(
    event: PlacementEvent, activity: ThreadActivity, reason: str
) -> None:
    """Johannes (27 Oct): working Threads aren't snoozable, and T3 Code's server refuses to
    settle a running Thread alike; a Thread waiting for a person's input isn't snoozable
    either. Un-settling, waking and pinning take a Thread back, so they stay open."""
    with pytest.raises(DmwError) as raised:
        require_placeable(event, activity)
    assert (raised.value.code, raised.value.details["reason"]) == (ErrorCode.THREAD_BUSY, reason)
    assert not is_idle(activity)
    for back in (PlacementEvent.UNSETTLE, PlacementEvent.WAKE, PlacementEvent.PIN):
        require_placeable(back, activity)
    assert is_idle(IDLE)
    assert can_settle(IDLE)


def test_a_thread_waiting_for_a_persons_input_can_be_settled() -> None:
    """Johannes, 1 Dec 13:15: "I at least want to be able to settle them, not being able to
    settle them clutters the left sidebar". Settling only takes it out of the list."""
    require_placeable(PlacementEvent.SETTLE, WAITING_FOR_INPUT)
    assert can_settle(WAITING_FOR_INPUT)
    assert not can_settle(WORKING)


@pytest.mark.asyncio
async def test_settling_a_run_waiting_for_input_writes_only_the_persons_placement() -> None:
    """Johannes, 1 Dec 13:15: settling a Run that waits for input takes it out of the
    person's list and decides nothing: the service has no log to write to here, and the step
    still waits. Snoozing it stays refused, and only its host settles it (30 Nov 13:40:
    other people's Runs are hidden, not settled)."""
    stored: list[object] = []
    thread_id = ThreadId.generate()
    record = cast("ThreadRecord", SimpleNamespace(thread_id=thread_id, project_id=PROJECT))
    host = UserId.generate()
    waiting_now = SimpleNamespace(
        state=ThreadState.LIVE,
        open_turn=None,
        open_human_step=SimpleNamespace(step_key="accept"),
        host=str(host),
    )

    async def find(user_id: UserId, found_thread: ThreadId) -> object:
        del user_id
        return active_placement(found_thread)

    async def save(*written: object, replacing: object) -> bool:
        stored.append((*written, replacing))
        return True

    async def publish(event: object) -> None:
        del event

    storage = SimpleNamespace(placements=SimpleNamespace(find=find, save=save))
    context = cast(
        "ServiceContext",
        SimpleNamespace(storage=storage, now=lambda: NOW, runner=placement_runner(waiting_now)),
    )
    service = ThreadPlacements(
        context,
        RunVisibility(context.storage, None),
        cast("EventBus", SimpleNamespace(publish=publish)),
    )
    with pytest.raises(DmwError) as raised:
        await service.place(host, record, PlacementEvent.SNOOZE, snoozed_until=LATER)
    assert raised.value.details["reason"] == "input"
    with pytest.raises(DmwError) as refused:
        await service.place(UserId.generate(), record, PlacementEvent.SETTLE, snoozed_until=None)
    assert refused.value.details["reason"] == "not_host"
    with pytest.raises(DmwError) as own:
        await service.place(host, record, PlacementEvent.HIDE, snoozed_until=None)
    assert own.value.code is ErrorCode.INVALID_VALUE
    settled = await service.place(host, record, PlacementEvent.SETTLE, snoozed_until=None)
    assert settled.state is PlacementState.SETTLED
    assert len(stored) == 1


@pytest.mark.parametrize("event", [PlacementEvent.PIN, PlacementEvent.SNOOZE])
def test_a_run_of_someone_else_is_hidden_from_any_place_and_unhidden(event: PlacementEvent) -> None:
    """R-9 (30 Nov 13:40): the person hides another's Run wherever it is in their list, also while
    it works, and has it back in their list on unhide. A pin goes, as when settling."""
    require_placeable(PlacementEvent.HIDE, WORKING)
    until = LATER if event is PlacementEvent.SNOOZE else None
    before = placed(active_placement(ThreadId.generate()), event, now=NOW, snoozed_until=until)
    hidden = placed(before, PlacementEvent.HIDE, now=NOW, snoozed_until=None)
    assert (hidden.state, hidden.pinned_at) == (PlacementState.SETTLED, None)
    back = placed(hidden, PlacementEvent.UNSETTLE, now=LATER, snoozed_until=None)
    assert (back.state, back.returned_at) == (PlacementState.ACTIVE, LATER)
    assert PlacementEvent.HIDE in PERSON_PLACEMENT_EVENTS


def test_a_new_person_step_brings_a_settled_thread_back_and_only_the_log_sends_it() -> None:
    """Sol, 1 Dec: settling sets aside the request it waits for, not every later one. A
    person step asked after the settle brings the Thread back to the active list, as a return
    the active order counts; a person can't send that event."""
    settled = placed(
        active_placement(ThreadId.generate()), PlacementEvent.SETTLE, now=NOW, snoozed_until=None
    )
    back = placed(settled, PlacementEvent.THREAD_ASKED, now=LATER, snoozed_until=None)
    assert (back.state, back.settled_at, back.returned_at) == (PlacementState.ACTIVE, None, LATER)
    assert PlacementEvent.THREAD_ASKED not in PERSON_PLACEMENT_EVENTS
