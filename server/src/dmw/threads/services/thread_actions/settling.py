"""Settle a Run in its host's list, and end it where their preference says so (F44, F69;
IM-THREADS): the one settle every caller uses, and Reopen, its way back.

Settle takes a Run out of the person's list and decides nothing (Johannes, 1 Dec 13:15). A
Run that waits for their input (`waits_for_input`) also ends (Close, which Reopen undoes)
when their `settle_waiting` preference says end (15 Dec). It settles first and ends second,
so a refused Settle has ended nothing, and a refused end leaves it settled and waiting, said
in its outcome, never silently. The caller hands in the facts as values, with the entry they
were read through: Close refuses once the log moved past it (a turn opened, an answer came),
which is the `END_REFUSED` outcome.

Reopen undoes both in one act: the Run is open again and back in its host's list. It reopens
first, so a refused Reopen moves nothing.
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
        self,
        person: UserId,
        thread: ThreadRecord,
        *,
        waits_for_input: bool,
        ends_waiting: bool,
        read_through: int,
    ) -> Settled:
        """`read_through`: the last entry `waits_for_input` was read at. A Settle the placement
        refuses (a working Run, someone else's) raises, and nothing was ended."""
        placement = await self._placements.place(
            person, thread, PlacementEvent.SETTLE, snoozed_until=None
        )
        ends = waits_for_input and ends_waiting
        refusal: DmwError | None = None
        if ends:
            try:
                await self._hosting.close(
                    thread.thread_id,
                    person,
                    actor_administers_project=False,
                    expected_last_entry=read_through,
                )
            except DmwError as refused:
                refusal = refused
        if not ends:
            outcome = SettleOutcome.SETTLED
        else:
            outcome = SettleOutcome.ENDED if refusal is None else SettleOutcome.END_REFUSED
        return Settled(outcome=outcome, placement=placement, end_refusal=refusal)

    async def reopen(self, host: UserId, thread: ThreadRecord) -> None:
        """Reopen the closed Run, and undo the settle it is under, if any, as read before: the
        host may act elsewhere while it reopens, and that newer act stands."""
        found = await self._placements.of_thread(host, thread.thread_id)
        await self._hosting.reopen(thread.thread_id, host)
        await self._placements.undo_settle(host, thread, found)
