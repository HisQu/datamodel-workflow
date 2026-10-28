"""F69: a person's inactive Threads settle themselves in their own list after the time they
chose, as T3 Code's "Auto-settle inactive threads" does; pinned, snoozed, woken and working
Threads keep their place. The rule is pure; the sweep runs over fakes of its storage."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.accounts.domain.preferences import AutoSettleAfter
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.threads.domain.placements import (
    PlacementEvent,
    PlacementState,
    ThreadActivity,
    active_placement,
    placed,
    settles_by_inactivity,
)
from dmw.threads.ports import AutoSettlePolicy
from dmw.threads.services.thread_actions.placements import ThreadPlacements
from tests.threads.services.thread_actions.placement_support import NOW, placement_runner

if TYPE_CHECKING:
    from dmw.kernel.events import EventBus
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.ports import AutoSettlePolicies
    from dmw.threads.services.dependencies import ServiceContext

IDLE: Final = ThreadActivity(working=False, asks_for_input=False)
CUTOFF: Final = NOW - timedelta(days=3)
OLD: Final = CUTOFF - timedelta(hours=1)


def test_only_an_idle_unpinned_thread_in_the_active_list_settles_once_quiet_long_enough() -> None:
    thread = ThreadId.generate()
    active = active_placement(thread)

    def settles(placement: ThreadPlacement | None, activity: ThreadActivity = IDLE) -> bool:
        return settles_by_inactivity(placement, activity, last_entry_at=OLD, cutoff=CUTOFF)

    assert settles(None)
    assert settles(active)
    assert not settles_by_inactivity(None, IDLE, last_entry_at=NOW, cutoff=CUTOFF)
    assert not settles(None, ThreadActivity(working=True, asks_for_input=False))
    assert not settles(None, ThreadActivity(working=False, asks_for_input=True))
    assert not settles(placed(active, PlacementEvent.PIN, now=OLD, snoozed_until=None))
    snoozed = placed(active, PlacementEvent.SNOOZE, now=OLD, snoozed_until=NOW)
    assert not settles(snoozed)
    assert not settles(placed(snoozed, PlacementEvent.THREAD_WOKE, now=OLD, snoozed_until=None))
    # Brought back to the list by the person after the cutoff: it counts as fresh.
    settled = placed(active, PlacementEvent.SETTLE, now=OLD, snoozed_until=None)
    assert not settles(placed(settled, PlacementEvent.UNSETTLE, now=NOW, snoozed_until=None))


def test_the_choices_are_fixed_spans_and_off_settles_nothing() -> None:
    assert AutoSettleAfter.OFF.inactive_for is None
    assert AutoSettleAfter.THREE_DAYS.inactive_for == timedelta(days=3)


@pytest.mark.asyncio
async def test_the_sweep_settles_each_persons_quiet_threads_in_their_own_list() -> None:
    project = ProjectId.generate()
    person, other = UserId.generate(), UserId.generate()
    quiet, pinned = ThreadId.generate(), ThreadId.generate()
    saved: list[tuple[UserId, ThreadId, PlacementState]] = []

    def record(thread_id: ThreadId) -> object:
        return SimpleNamespace(
            thread_id=thread_id, project_id=project, last_entry_at=OLD, activity=lambda: IDLE
        )

    async def list_quiet_of_project(project_id: ProjectId, *, before: object) -> list[object]:
        assert (project_id, before) == (project, CUTOFF)
        return [record(quiet), record(pinned)]

    pin = placed(active_placement(pinned), PlacementEvent.PIN, now=OLD, snoozed_until=None)

    async def of_project(user_id: UserId, project_id: ProjectId) -> list[ThreadPlacement]:
        del user_id, project_id
        return [pin]

    async def find(user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
        del user_id
        return active_placement(thread_id)

    async def save(user_id: UserId, project_id: ProjectId, placement: ThreadPlacement) -> None:
        del project_id
        saved.append((user_id, placement.thread_id, placement.state))

    async def publish(event: object) -> None:
        del event

    async def auto_settling() -> list[AutoSettlePolicy]:
        return [
            AutoSettlePolicy(user_id=person, inactive_for=timedelta(days=3), project_ids=(project,))
        ]

    storage = SimpleNamespace(
        threads=SimpleNamespace(list_quiet_of_project=list_quiet_of_project),
        placements=SimpleNamespace(of_project=of_project, find=find, save=save),
    )
    idle_view = SimpleNamespace(open_turn=None, open_human_step=None)
    context = cast(
        "ServiceContext",
        SimpleNamespace(storage=storage, now=lambda: NOW, runner=placement_runner(idle_view)),
    )
    service = ThreadPlacements(
        context,
        cast("EventBus", SimpleNamespace(publish=publish)),
        auto_settle=cast("AutoSettlePolicies", SimpleNamespace(auto_settling=auto_settling)),
    )

    await service.settle_inactive()

    assert saved == [(person, quiet, PlacementState.SETTLED)]
    assert other not in {user for user, _, _ in saved}
