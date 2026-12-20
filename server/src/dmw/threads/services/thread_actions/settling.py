"""Settle a Run in its host's list, and end it first where their preference says so (F44,
F69; IM-THREADS): the one settle every caller uses.

Settle takes a Run out of the person's list and decides nothing (Johannes, 1 Dec 13:15). A
Run that waits for their input also ends (Close, which Reopen undoes) when their
`settle_waiting` preference says end (15 Dec). Whether it waits for their input is module C's
(`viewer_waits`), from its list line and the Runs their review inbox says wait for them. A
refused end still settles, and says so in its outcome, never silently.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, final

from dmw.kernel.errors import DmwError
from dmw.threads.domain.placements import PlacementEvent
from dmw.threads.domain.viewer_waits import (
    SettleOutcome,
    ends_on_settle,
    viewer_status,
    waits_for_input,
)

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.domain.status_projection import ThreadProjection
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_actions.placements import ThreadPlacements
    from dmw.threads.services.thread_actions.thread_control import Hosting


class ListedRun(Protocol):
    """What Settle reads of a Run's list line (`ThreadListing`)."""

    @property
    def projection(self) -> ThreadProjection: ...
    @property
    def host(self) -> str: ...
    @property
    def can_settle(self) -> bool: ...


class RunListings(Protocol):
    """The Runs' list lines (`ThreadReads`)."""

    async def listing(self, thread_id: ThreadId) -> ListedRun | None: ...


@dataclass(frozen=True, slots=True)
class Settled:
    outcome: SettleOutcome
    placement: ThreadPlacement
    end_refusal: DmwError | None = None
    """Why its end was refused, with `END_REFUSED`."""


@final
class RunSettling:
    __slots__ = ("_hosting", "_placements", "_reads")

    def __init__(self, reads: RunListings, hosting: Hosting, placements: ThreadPlacements) -> None:
        self._reads = reads
        self._hosting = hosting
        self._placements = placements

    async def settle(
        self,
        person: UserId,
        thread: ThreadRecord,
        *,
        waiting: Collection[ThreadId],
        ends_waiting: bool,
    ) -> Settled:
        """`waiting`: the Runs that wait for the person (`runs_waiting`); `ends_waiting`: their
        preference ends a waiting Run on Settle. A Settle the placement refuses (a working Run,
        someone else's) raises, and nothing was ended."""
        listing = await self._reads.listing(thread.thread_id)
        ends = listing is not None and ends_on_settle(
            waits_for_input=waits_for_input(
                viewer_status(
                    listing.projection.display_status,
                    listing.projection.waited_on_status,
                    waits_for_viewer=thread.thread_id in waiting,
                ),
                host=listing.host,
                viewer=str(person),
                can_settle=listing.can_settle,
            ),
            ends_waiting=ends_waiting,
        )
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
            return Settled(outcome=SettleOutcome.SETTLED, placement=placement)
        if refusal is not None:
            return Settled(
                outcome=SettleOutcome.END_REFUSED, placement=placement, end_refusal=refusal
            )
        return Settled(outcome=SettleOutcome.ENDED, placement=placement)
