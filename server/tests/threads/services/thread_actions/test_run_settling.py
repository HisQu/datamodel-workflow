"""Spec: WEB-1 (the orchestrator's brief of 20 Dec) on Johannes's words of 1 Dec 13:07 and 13:15
and 15 Dec 10:46: Settle is one command of module C. It always settles. It ends a Run first
only when the Run waits for its host's input and their preference says end, and a refused end
is said in its outcome, never swallowed. Stand-ins for the list line, Close and the placement
write; fictional IDs."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from dmw.threads.domain.placements import PlacementEvent, PlacementState, ThreadPlacement
from dmw.threads.domain.thread_status import ThreadDisplayStatus, waited_on_status
from dmw.threads.domain.viewer_waits import SettleOutcome
from dmw.threads.services.thread_actions.settling import RunSettling

if TYPE_CHECKING:
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_actions.placements import ThreadPlacements
    from dmw.threads.services.thread_actions.settling import RunListings
    from dmw.threads.services.thread_actions.thread_control import Hosting

pytestmark = pytest.mark.asyncio

ADA: Final = UserId.generate()
RUN: Final = ThreadId.generate()


@dataclass
class _World:
    """The Run's list line, and what Close and the placement write did."""

    status: ThreadDisplayStatus
    host: UserId = ADA
    can_settle: bool = True
    close_refused: bool = False
    settle_refused: bool = False
    calls: list[str] = field(default_factory=list)

    def settling(self) -> RunSettling:
        async def listing(thread_id: ThreadId) -> object:
            del thread_id
            projection = SimpleNamespace(
                display_status=self.status, waited_on_status=waited_on_status(self.status)
            )
            return SimpleNamespace(
                projection=projection, host=str(self.host), can_settle=self.can_settle
            )

        async def close(thread_id: ThreadId, actor: UserId, **_: object) -> None:
            del thread_id, actor
            self.calls.append("close")
            if self.close_refused:
                raise DmwError(ErrorCode.THREAD_BUSY, "A fictional turn opened meanwhile.")

        async def place(
            person: UserId, thread: object, event: PlacementEvent, **_: object
        ) -> ThreadPlacement:
            del person, thread
            self.calls.append(event.value)
            if self.settle_refused:
                raise DmwError(ErrorCode.PERMISSION_DENIED, "Not a fictional host's Run.")
            return ThreadPlacement(thread_id=RUN, state=PlacementState.SETTLED)

        return RunSettling(
            cast("RunListings", SimpleNamespace(listing=listing)),
            cast("Hosting", SimpleNamespace(close=close)),
            cast("ThreadPlacements", SimpleNamespace(place=place)),
        )

    async def settle(self, *, waits_for_ada: bool, ends_waiting: bool = True) -> SettleOutcome:
        settled = await self.settling().settle(
            ADA,
            cast("ThreadRecord", SimpleNamespace(thread_id=RUN)),
            waiting={RUN} if waits_for_ada else set(),
            ends_waiting=ends_waiting,
        )
        if settled.outcome is SettleOutcome.END_REFUSED:
            assert settled.end_refusal is not None
            assert settled.end_refusal.code is ErrorCode.THREAD_BUSY
        return settled.outcome


async def test_a_run_waiting_for_its_hosts_input_ends_then_settles() -> None:
    by_step = _World(ThreadDisplayStatus.INPUT)
    assert await by_step.settle(waits_for_ada=False) is SettleOutcome.ENDED
    assert by_step.calls == ["close", "settle"]
    # A ready Run whose review waits for its host shows them Input, so it ends alike.
    by_review = _World(ThreadDisplayStatus.READY)
    assert await by_review.settle(waits_for_ada=True) is SettleOutcome.ENDED
    assert by_review.calls == ["close", "settle"]


@pytest.mark.parametrize(
    "world",
    [
        _World(ThreadDisplayStatus.READY),
        _World(ThreadDisplayStatus.DONE),
        _World(ThreadDisplayStatus.INPUT, host=UserId.generate()),
    ],
    ids=["ready, nothing waits for its host", "done", "someone else's"],
)
async def test_a_run_not_waiting_for_its_hosts_input_is_only_settled(world: _World) -> None:
    assert await world.settle(waits_for_ada=False) is SettleOutcome.SETTLED
    assert world.calls == ["settle"]


async def test_the_person_who_keeps_waiting_runs_settles_without_ending() -> None:
    world = _World(ThreadDisplayStatus.INPUT)
    assert await world.settle(waits_for_ada=True, ends_waiting=False) is SettleOutcome.SETTLED
    assert world.calls == ["settle"]


async def test_a_refused_end_still_settles_and_says_so() -> None:
    world = _World(ThreadDisplayStatus.INPUT, close_refused=True)
    assert await world.settle(waits_for_ada=False) is SettleOutcome.END_REFUSED
    assert world.calls == ["close", "settle"]


async def test_a_refused_settle_ends_nothing() -> None:
    working = _World(ThreadDisplayStatus.WORKING, can_settle=False, settle_refused=True)
    with pytest.raises(DmwError):
        await working.settle(waits_for_ada=True)
    assert working.calls == ["settle"]
