"""Spec: WEB-1 (the orchestrator's brief of 20 Dec) on Johannes's words of 1 Dec 13:07 and 13:15
and 15 Dec 10:46: Settle is one command of module C. It always settles. It also ends a Run
only when the Run waits for its host's input and their preference says end. It settles first,
so a refused Settle ends nothing; a refused end is said in its outcome, never swallowed.
Stand-ins for Close and the placement write; fictional IDs."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from dmw.threads.domain.placements import PlacementEvent, PlacementState, ThreadPlacement
from dmw.threads.domain.viewer_waits import SettleOutcome
from dmw.threads.services.thread_actions.settling import RunSettling

if TYPE_CHECKING:
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_actions.placements import ThreadPlacements
    from dmw.threads.services.thread_actions.thread_control import Hosting

pytestmark = pytest.mark.asyncio

ADA: Final = UserId.generate()
RUN: Final = ThreadId.generate()
READ_THROUGH: Final = 12


@dataclass
class _World:
    """What Close and the placement write did, and whether each refuses."""

    close_refused: bool = False
    settle_refused: bool = False
    reopen_refused: bool = False
    calls: list[str] = field(default_factory=list)

    async def reopen(self) -> None:
        async def reopen(thread_id: ThreadId, actor: UserId) -> None:
            assert (thread_id, actor) == (RUN, ADA)
            self.calls.append("reopen")
            if self.reopen_refused:
                raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "The fictional Run is open.")

        found = ThreadPlacement(thread_id=RUN, state=PlacementState.SETTLED)

        async def of_thread(person: UserId, thread_id: ThreadId) -> ThreadPlacement:
            assert (person, thread_id) == (ADA, RUN)
            return found

        async def undo_settle(
            person: UserId, thread: ThreadRecord, settled: ThreadPlacement
        ) -> None:
            assert (person, thread.thread_id, settled) == (ADA, RUN, found)
            self.calls.append("undo settle")

        settling = RunSettling(
            cast("Hosting", SimpleNamespace(reopen=reopen)),
            cast("ThreadPlacements", SimpleNamespace(of_thread=of_thread, undo_settle=undo_settle)),
        )
        await settling.reopen(ADA, cast("ThreadRecord", SimpleNamespace(thread_id=RUN)))

    async def settle(self, *, waits_for_input: bool, ends_waiting: bool = True) -> SettleOutcome:
        async def close(
            thread_id: ThreadId, actor: UserId, *, expected_last_entry: int, **_: object
        ) -> None:
            del thread_id, actor
            self.calls.append(f"close after {expected_last_entry}")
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

        settling = RunSettling(
            cast("Hosting", SimpleNamespace(close=close)),
            cast("ThreadPlacements", SimpleNamespace(place=place)),
        )
        settled = await settling.settle(
            ADA,
            cast("ThreadRecord", SimpleNamespace(thread_id=RUN)),
            waits_for_input=waits_for_input,
            ends_waiting=ends_waiting,
            read_through=READ_THROUGH,
        )
        assert (settled.end_refusal is not None) is (settled.outcome is SettleOutcome.END_REFUSED)
        return settled.outcome


async def test_a_run_waiting_for_its_hosts_input_settles_then_ends_as_read() -> None:
    world = _World()
    assert await world.settle(waits_for_input=True) is SettleOutcome.ENDED
    # Close only while the log is where the decision read it (round 1 review, finding 5).
    assert world.calls == ["settle", "close after 12"]


async def test_a_run_not_waiting_for_its_hosts_input_is_only_settled() -> None:
    world = _World()
    assert await world.settle(waits_for_input=False) is SettleOutcome.SETTLED
    assert world.calls == ["settle"]


async def test_the_person_who_keeps_waiting_runs_settles_without_ending() -> None:
    world = _World()
    assert await world.settle(waits_for_input=True, ends_waiting=False) is SettleOutcome.SETTLED
    assert world.calls == ["settle"]


async def test_a_refused_end_still_settles_and_says_so() -> None:
    world = _World(close_refused=True)
    assert await world.settle(waits_for_input=True) is SettleOutcome.END_REFUSED
    assert world.calls == ["settle", "close after 12"]


async def test_a_refused_settle_ends_nothing_even_for_a_waiting_run() -> None:
    """Round 1 review, finding 1: a waiting Run whose placement write is refused (settled
    already in another tab, say) must not be ended."""
    refused = _World(settle_refused=True)
    with pytest.raises(DmwError):
        await refused.settle(waits_for_input=True)
    assert refused.calls == ["settle"]


async def test_reopen_is_the_one_act_that_brings_a_settled_and_ended_run_back() -> None:
    """T-5: Settle did two things to the Run, so its undo does both. It reopens first: a Run
    whose Reopen is refused stays where its host put it."""
    world = _World()
    await world.reopen()
    assert world.calls == ["reopen", "undo settle"]
    refused = _World(reopen_refused=True)
    with pytest.raises(DmwError):
        await refused.reopen()
    assert refused.calls == ["reopen"]
