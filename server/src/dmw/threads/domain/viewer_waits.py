"""What a person's own waiting work means for their Runs (FR-UI-3, W-22; WEB-1). Pure.

What waits for a person is modules B's and D's to say: a review they decide or that was sent
back to them, a knowledge data result they curate (their review inbox). Module C says what
that means for the Runs it belongs to, once, for every caller: which Runs wait for the person,
what such a Run shows them (`waited_on_status`), which waiting item they set aside by settling
its Run, and whether settling a Run also ends it. The web app words these; it decides none.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.threads.domain.thread_status import ThreadDisplayStatus

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable

    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.status_projection import ThreadProjection


def waiting_run(deciding: ThreadId | None, made_in: Iterable[ThreadId] = ()) -> ThreadId | None:
    """The one Run an item waits in for the person, which answers everything: whose row shows
    Input, what Settle all takes, what settling sets aside and what the count follows. It is
    the Run whose step decides the item, where a send-back also makes the rework due; until a
    step has claimed it, the one Run it was made in. `None`, a row of its own: no origin, or
    several Runs it was made in, as a batch's change set (the orchestrator, 20 Dec)."""
    if deciding is not None:
        return deciding
    origins = frozenset(made_in)
    return next(iter(origins)) if len(origins) == 1 else None


def runs_waiting(runs: Iterable[ThreadId | None]) -> frozenset[ThreadId]:
    """The Runs that wait for the person, each item's `waiting_run`. Each shows the person its
    `waited_on_status` and stays in their Active list (the orchestrator, 5 Nov 08:32 and 08:49:
    an item whose Run is listed is that Run's row)."""
    return frozenset(run for run in runs if run is not None)


def set_aside(run: ThreadId | None, settled: Collection[ThreadId]) -> bool:
    """The person settled the Run the item waits in (`waiting_run`): settling means "not now",
    so the item leaves their count and needs no row of its own, until a new request of that
    Run brings the Run back (the orchestrator's decision of 1 Dec, on Johannes's 13:15 words:
    "not being able to settle them clutters the left sidebar")."""
    return run is not None and run in settled


def waits_for_input(
    projection: ThreadProjection,
    *,
    waits_for_viewer: bool,
    host: str,
    viewer: str,
    can_settle: bool,
) -> bool:
    """The person's own Run, which they may settle, shows them Input: its `waited_on_status`
    while it waits for them (`runs_waiting`), else its own. What Settle all takes, and what
    Settle ends where they chose so (Johannes, 1 Dec 13:07 and 15 Dec)."""
    status = projection.waited_on_status if waits_for_viewer else projection.display_status
    return host == viewer and can_settle and status is ThreadDisplayStatus.INPUT


class SettleOutcome(StrEnum):
    """What one Settle did: it settles, and also ends the Run where the person's preference
    says so and the Run waits for their input (`RunSettling`); or it was refused."""

    SETTLED = "settled"
    ENDED = "ended"
    """Settled, and ended first (Close): it decides nothing, and Reopen undoes it."""
    END_REFUSED = "end_refused"
    """Settled, but its end was refused (a turn opened meanwhile, say): it waits on."""
    REFUSED = "refused"
    """Not settled (a working Run, someone else's): nothing was ended either."""
