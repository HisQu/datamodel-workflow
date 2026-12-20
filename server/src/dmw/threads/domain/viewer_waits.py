"""What a person's own waiting work means for their Runs (FR-UI-3, W-22; WEB-1). Pure.

What waits for a person is modules B's and D's to say: a review they decide or that was sent
back to them, a knowledge data result they curate (their review inbox). Module C says what
that means for the Runs it belongs to, once, for every caller: which Runs wait for the person,
what such a Run shows them (`waited_on_status`), which waiting item they set aside by settling
its Run, and whether settling a Run also ends it. The web app words these; it decides none.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.threads.domain.thread_status import ThreadDisplayStatus

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable

    from dmw.kernel.ids import ThreadId


@dataclass(frozen=True, slots=True)
class WaitingWork:
    """One item waiting for the person, by the Runs it belongs to."""

    deciding_run: ThreadId | None
    """The Run whose step decides it; `None` when no Run's step does."""
    made_in: tuple[ThreadId, ...] = ()
    """The Runs it was made in, beside the deciding one."""


def runs_waiting(work: Iterable[WaitingWork]) -> frozenset[ThreadId]:
    """The Runs that wait for the person: each item's deciding Run and the Runs it was made
    in. Each shows the person its `waited_on_status` and stays in their Active list (the
    orchestrator, 5 Nov 08:32 and 08:49: an item whose Run is listed is that Run's row)."""
    return frozenset(
        run
        for item in work
        for run in (
            *((item.deciding_run,) if item.deciding_run is not None else ()),
            *item.made_in,
        )
    )


def set_aside(item: WaitingWork, settled: Collection[ThreadId]) -> bool:
    """The person settled the item's deciding Run: settling means "not now", so the item
    leaves their count and needs no row of its own, until a new request of that Run brings
    the Run back (the orchestrator's decision of 1 Dec, on Johannes's 13:15 words: "not being
    able to settle them clutters the left sidebar"). Only the deciding Run sets an item aside:
    a Run it was only made in decides nothing of it."""
    return item.deciding_run is not None and item.deciding_run in settled


def viewer_status(
    display_status: ThreadDisplayStatus,
    waited_on_status: ThreadDisplayStatus,
    *,
    waits_for_viewer: bool,
) -> ThreadDisplayStatus:
    """What the Run shows this person: its `waited_on_status` while it waits for them
    (`runs_waiting`), its own status otherwise."""
    return waited_on_status if waits_for_viewer else display_status


def waits_for_input(
    status: ThreadDisplayStatus, *, host: str, viewer: str, can_settle: bool
) -> bool:
    """The person's own Run, which they may settle, shows them Input (`status`, their
    `viewer_status`): what Settle all takes, and what Settle ends where they chose so
    (Johannes, 1 Dec 13:07 and 15 Dec)."""
    return host == viewer and can_settle and status is ThreadDisplayStatus.INPUT


class SettleOutcome(StrEnum):
    """What one Settle did: it settles, and also ends the Run where the person's preference
    says so and the Run waits for their input (`ends_on_settle`); or it was refused."""

    SETTLED = "settled"
    ENDED = "ended"
    """Settled, and ended first (Close): it decides nothing, and Reopen undoes it."""
    END_REFUSED = "end_refused"
    """Settled, but its end was refused (a turn opened meanwhile, say): it waits on."""
    REFUSED = "refused"
    """Not settled (a working Run, someone else's): nothing was ended either."""


def ends_on_settle(*, waits_for_input: bool, ends_waiting: bool) -> bool:
    """Settle ends a Run that waits for the person's input when their preference says so
    (`settle_waiting`: end; Johannes, 15 Dec 10:46: "can't i have some setting to autodecline
    them?")."""
    return waits_for_input and ends_waiting
