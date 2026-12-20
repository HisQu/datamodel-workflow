"""Settle a Run in its host's list, and end it first where their preference says so (F44,
F69; IM-THREADS): the one settle every caller uses.

Settle takes a Run out of the person's list and decides nothing (Johannes, 1 Dec 13:15). A
Run that waits for their input (`waits_for_input`) also ends first (Close, which Reopen
undoes) when their `settle_waiting` preference says end (15 Dec). A refused end still
settles, and says so in its outcome, never silently. The caller hands in both facts as
values: a turn opened since they were read makes Close refuse, which is the `END_REFUSED`
outcome, and the placement write checks again under the Thread's lock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError
from dmw.threads.domain.placements import PlacementEvent
from dmw.threads.domain.viewer_waits import SettleOutcome

if TYPE_CHECKING:
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_actions.placements import ThreadPlacements
    from dmw.threads.services.thread_actions.thread_control import Hosting


@dataclass(frozen=True, slots=True)
class Settled:
    outcome: SettleOutcome
    placement: ThreadPlacement
    end_refusal: DmwError | None = None
    """Why its end was refused, with `END_REFUSED`."""


@final
class RunSettling:
    __slots__ = ("_hosting", "_placements")

    def __init__(self, hosting: Hosting, placements: ThreadPlacements) -> None:
        self._hosting = hosting
        self._placements = placements

    async def settle(
        self, person: UserId, thread: ThreadRecord, *, waits_for_input: bool, ends_waiting: bool
    ) -> Settled:
        """A Settle the placement refuses (a working Run, someone else's) raises, and nothing
        was ended: only the person's own Run can wait for their input."""
        ends = waits_for_input and ends_waiting
        refusal: DmwError | None = None
        if ends:
            try:
                await self._hosting.close(thread.thread_id, person, actor_administers_project=False)
            except DmwError as refused:
                refusal = refused
        placement = await self._placements.place(
            person, thread, PlacementEvent.SETTLE, snoozed_until=None
        )
        if not ends:
            outcome = SettleOutcome.SETTLED
        else:
            outcome = SettleOutcome.ENDED if refusal is None else SettleOutcome.END_REFUSED
        return Settled(outcome=outcome, placement=placement, end_refusal=refusal)
