"""Where a Thread sits in one person's Thread list: active, settled or snoozed, and pinned or
not (F44).

As in T3 Code: settling moves a Thread out of the active list until it is un-settled, snoozing
hides it until a chosen time, and pinning keeps it at the top. A placement is the person's own;
the Thread and the other participants' lists don't change. A Thread nobody placed is active and
unpinned, so it has no record.

Pins follow T3 Code: pinning un-settles a Thread and ends its snooze; settling unpins it;
snoozing keeps the pin, and the list shows a snoozed Thread under Snoozed until it wakes. As
T3 Code's dragged pins, a pin may have a place among the person's pins: dragging sends the
whole new order, kept apart from the placements, each entry naming the pin it orders by
when that pin began (`pin_order_entries`). A pinned Thread takes its place when read, only
from an entry for its current pin (`listed_placements`); pins without one follow, newest
Thread first.

A snoozed Thread wakes in two ways. Its time passes: the web app reads that from
`snoozed_until`, which can't be undone. Or the Thread wakes it (Johannes, 27 Oct): it starts
working after the snooze began, which wakes everyone's snooze, or it asks for a person step,
which wakes only the people it asks. Module C records that as `woke` when the entry is
appended, so the badge stays until the person opens the Thread.

What can be settled or snoozed follows T3 Code, and Johannes (27 Oct): a working Thread can't
be snoozed ("Working threads are not snoozeable"), nor one waiting for a person's input, and T3
Code's server refuses to settle a running Thread alike. Unlike T3 Code, a Thread waiting for a
person's input may be settled (Johannes, 1 Dec 13:15: "I at least want to be able to settle
them, not being able to settle them clutters the left sidebar"): settling only takes it out of
the person's list; nothing is decided, and its step waits on for whoever answers it.

Someone else's Run is hidden, not settled: the same state, out of this person's list until they
bring it back, reached by an event of its own, as their list is all it changes, whatever the Run
does (PRV-191).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import StateMachine, Transition
from dmw.threads.domain.lifecycles import ThreadState

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.path_types import PathView


class PlacementState(StrEnum):
    ACTIVE = "active"
    SETTLED = "settled"
    SNOOZED = "snoozed"
    WOKE = "woke"
    """Woken early by the Thread itself; a snooze whose time passed stays `snoozed`."""


class PlacementEvent(StrEnum):
    SETTLE = "settle"
    HIDE = "hide"
    """Settle's counterpart for someone else's Run (`require_fitting_host`), working or not."""
    UNSETTLE = "unsettle"
    """Brings back what the person settled or hid."""
    SNOOZE = "snooze"
    WAKE = "wake"
    """Ends a snooze early, or dismisses the Woke badge once it has ended."""
    PIN = "pin"
    UNPIN = "unpin"
    THREAD_WOKE = "thread_woke"
    """After the snooze began, the Thread started working or asked this person for a person
    step; module C's own event."""
    THREAD_ASKED = "thread_asked"
    """After the person settled the Thread, it asked them for a new person step: it comes back
    to their active list. The request they set aside keeps it settled (Johannes, 1 Dec 13:15);
    fresh work for them doesn't stay hidden (Sol, 1 Dec). Module C's own event."""
    AUTO_SETTLE = "auto_settle"
    """The person's auto-settle time passed (F69); module C's own event. Unlike their own
    Settle, it takes only an active, unpinned placement (`may_auto_settle`)."""


PERSON_PLACEMENT_EVENTS: Final = frozenset(
    {
        PlacementEvent.SETTLE,
        PlacementEvent.HIDE,
        PlacementEvent.UNSETTLE,
        PlacementEvent.SNOOZE,
        PlacementEvent.WAKE,
        PlacementEvent.PIN,
        PlacementEvent.UNPIN,
    }
)
"""The events a person sends; `thread_woke` and `thread_asked` come only from the Thread's log,
`auto_settle` only from the person's auto-settle."""


PLACEMENT_STATE_MACHINE: Final = StateMachine[PlacementState, PlacementEvent](
    name="thread_placement",
    transitions=[
        Transition(PlacementState.ACTIVE, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.SNOOZED, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.WOKE, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.ACTIVE, PlacementEvent.HIDE, PlacementState.SETTLED),
        Transition(PlacementState.SNOOZED, PlacementEvent.HIDE, PlacementState.SETTLED),
        Transition(PlacementState.WOKE, PlacementEvent.HIDE, PlacementState.SETTLED),
        # Auto-settle leaves snoozed and woken Threads where the person put them.
        Transition(PlacementState.ACTIVE, PlacementEvent.AUTO_SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.SETTLED, PlacementEvent.UNSETTLE, PlacementState.ACTIVE),
        Transition(PlacementState.SETTLED, PlacementEvent.THREAD_ASKED, PlacementState.ACTIVE),
        Transition(PlacementState.ACTIVE, PlacementEvent.SNOOZE, PlacementState.SNOOZED),
        Transition(PlacementState.SNOOZED, PlacementEvent.SNOOZE, PlacementState.SNOOZED),
        Transition(PlacementState.WOKE, PlacementEvent.SNOOZE, PlacementState.SNOOZED),
        Transition(PlacementState.SNOOZED, PlacementEvent.WAKE, PlacementState.ACTIVE),
        Transition(PlacementState.WOKE, PlacementEvent.WAKE, PlacementState.ACTIVE),
        Transition(PlacementState.SNOOZED, PlacementEvent.THREAD_WOKE, PlacementState.WOKE),
        # Pinning brings a Thread back to the active list, as in T3 Code.
        Transition(PlacementState.ACTIVE, PlacementEvent.PIN, PlacementState.ACTIVE),
        Transition(PlacementState.SETTLED, PlacementEvent.PIN, PlacementState.ACTIVE),
        Transition(PlacementState.SNOOZED, PlacementEvent.PIN, PlacementState.ACTIVE),
        # A woken Thread stays Woke when pinned: only opening it ends the badge (Johannes).
        Transition(PlacementState.WOKE, PlacementEvent.PIN, PlacementState.WOKE),
        # A settled Thread has no pin (settling unpins it), so it can't be unpinned.
        Transition(PlacementState.ACTIVE, PlacementEvent.UNPIN, PlacementState.ACTIVE),
        Transition(PlacementState.SNOOZED, PlacementEvent.UNPIN, PlacementState.SNOOZED),
        Transition(PlacementState.WOKE, PlacementEvent.UNPIN, PlacementState.WOKE),
    ],
)

_RETURNS: Final = frozenset(
    {PlacementEvent.UNSETTLE, PlacementEvent.WAKE, PlacementEvent.PIN, PlacementEvent.THREAD_ASKED}
)
"""The events that take a Thread from Settled or Snoozed back to the active list."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadPlacement:
    thread_id: ThreadId
    state: PlacementState
    pinned_at: datetime | None = None
    settled_at: datetime | None = None
    snoozed_at: datetime | None = None
    """When the snooze began: work or a person step asked for after it wakes the Thread early."""
    snoozed_until: datetime | None = None
    woke_at: datetime | None = None
    """When the Thread woke the snooze, while `woke`."""
    returned_at: datetime | None = None
    """When the person last brought it back to the active list: the active order counts it,
    as T3 Code's does."""


def active_placement(thread_id: ThreadId) -> ThreadPlacement:
    return ThreadPlacement(thread_id=thread_id, state=PlacementState.ACTIVE)


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadActivity:
    """What the Thread is doing now, as far as settling and snoozing go."""

    working: bool
    """It has an open turn: queued, sent to the connector, running or being cancelled. A turn
    that waits for its tool's approval on the host's PC is not work (TR-B1-01): the Thread
    may still be settled or snoozed, as before the wait was kept (question 4, 27 Oct)."""
    asks_for_input: bool
    """A person step waits for an answer."""


ASKS_ABOUT_ACTIVITY: Final = frozenset({PlacementEvent.SETTLE, PlacementEvent.SNOOZE})
"""Un-settling, waking and pinning take a Thread back to the list, so they stay open; hiding
someone else's Run is open whatever it does (PRV-191)."""
ASKS_WHOSE_RUN: Final = frozenset({PlacementEvent.SETTLE, PlacementEvent.HIDE})
"""Settling is for one's own Run, hiding for someone else's (`require_fitting_host`)."""


def thread_activity(
    *, state: ThreadState, turn_open: bool, turn_awaits_approval: bool, request_open: bool
) -> ThreadActivity:
    """The one rule for what a Thread does now, from its folded log (`activity_of`) or its list
    record, which mirrors it. A closed Run asks no one, as its guards refuse every answer
    (`request_audience`): a request left open when it closed keeps nothing from settling it
    (Johannes, 3 Nov: broken Runs are closed and put away)."""
    return ThreadActivity(
        working=turn_open and not turn_awaits_approval,
        asks_for_input=request_open and state is not ThreadState.CLOSED,
    )


def activity_of(view: PathView, *, turn_awaits_approval: bool) -> ThreadActivity:
    """What the Thread does now, from its folded log and whether its open turn's record waits
    for a tool approval."""
    return thread_activity(
        state=view.state,
        turn_open=view.open_turn is not None,
        turn_awaits_approval=turn_awaits_approval,
        request_open=view.open_human_step is not None,
    )


def can_settle(activity: ThreadActivity) -> bool:
    """Not working: a Thread waiting for a person's input may be settled, which decides
    nothing (Johannes, 1 Dec 13:15). The Thread list carries it."""
    return not activity.working


def is_idle(activity: ThreadActivity) -> bool:
    """Neither working nor waiting for a person's input: it may be snoozed, and auto-settle
    takes it. The Thread list carries it as `can_snooze`."""
    return not (activity.working or activity.asks_for_input)


def require_placeable(event: PlacementEvent, activity: ThreadActivity) -> None:
    """A working Thread can't be settled or snoozed (Johannes, 27 Oct; T3 Code), nor snoozed
    while it waits for a person's input: the request already woke any snooze it met. Settling
    one that waits takes it out of the list only."""
    if event not in ASKS_ABOUT_ACTIVITY:
        return
    if not can_settle(activity):
        raise DmwError(
            ErrorCode.THREAD_BUSY,
            f"A working Thread can't be {event.value}d. Try again once its turn has ended.",
            details={"reason": "working", "event": event.value},
        )
    if event is PlacementEvent.SNOOZE and not is_idle(activity):
        raise DmwError(
            ErrorCode.THREAD_BUSY,
            "This Thread waits for a person's input and can't be snoozed. "
            "Answer the step, or settle it.",
            details={"reason": "input", "event": event.value},
        )


def require_fitting_host(event: PlacementEvent, *, host: str, person: str) -> None:
    """Only a Run's host settles it: other people's Runs are hidden, not settled (Johannes,
    30 Nov 13:40: "we don'T want to settle them we can hide them and unhide them sure"; the
    orchestrator, 1 Dec). The Thread list is the same for everyone and carries `host`, so the
    web app offers Settle on the person's own Runs and Hide on the others. Un-settling brings
    either back."""
    if event is PlacementEvent.HIDE and host == person:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Your own Run is settled, not hidden.",
            details={"field": "event", "event": event.value},
        )
    if event is PlacementEvent.SETTLE and host != person:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Only the Run's host settles it. Someone else's Run is hidden, not settled.",
            details={"reason": "not_host", "event": PlacementEvent.SETTLE.value},
        )


def may_auto_settle(placement: ThreadPlacement) -> bool:
    """Auto-settle takes only an active, unpinned placement: pinned, snoozed, woken and settled
    Threads keep the place the person gave them."""
    allowed = PLACEMENT_STATE_MACHINE.allowed_events(placement.state)
    return PlacementEvent.AUTO_SETTLE in allowed and placement.pinned_at is None


def settles_by_inactivity(
    placement: ThreadPlacement | None,
    activity: ThreadActivity,
    *,
    last_entry_at: datetime,
    cutoff: datetime,
) -> bool:
    """Whether the person's auto-settle settles the Thread now (F69, T3 Code's "Auto-settle
    inactive threads"): it is in their active list, unpinned, idle, and nothing happened
    in it, nor did they bring it back, since `cutoff`."""
    if placement is not None and not may_auto_settle(placement):
        return False
    returned_at = placement.returned_at if placement is not None else None
    last_active = last_entry_at if returned_at is None else max(last_entry_at, returned_at)
    return is_idle(activity) and last_active < cutoff


MAXIMUM_PIN_ORDER: Final = 1000
"""The most pins one new order may name."""


def checked_pin_order(order: Sequence[ThreadId]) -> tuple[ThreadId, ...]:
    """A person's new pin order, as dragging sends it: each Thread once, a bounded number."""
    if len(order) > MAXIMUM_PIN_ORDER or len(set(order)) != len(order):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"A pin order names each Thread once, at most {MAXIMUM_PIN_ORDER} of them.",
            details={"field": "thread_ids"},
        )
    return tuple(order)


@dataclass(frozen=True, slots=True, kw_only=True)
class PinOrderEntry:
    thread_id: ThreadId
    pinned_at: datetime
    """The pin it orders, by when that pin began. Pinned again later, the Thread has another
    pin, so an entry left from the earlier one is ignored (Sol, 27 Oct)."""


def pin_order_entries(
    order: Sequence[ThreadId], placements: Sequence[ThreadPlacement]
) -> tuple[PinOrderEntry, ...]:
    """A person's new pin order as stored: an entry for each Thread pinned now, naming its
    pin. A Thread no longer pinned is left out, and nothing else is kept from earlier orders."""
    pinned = {
        placement.thread_id: placement.pinned_at
        for placement in placements
        if placement.pinned_at is not None
    }
    return tuple(
        PinOrderEntry(thread_id=thread_id, pinned_at=pinned[thread_id])
        for thread_id in checked_pin_order(order)
        if thread_id in pinned
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class ListedPlacement:
    placement: ThreadPlacement
    pin_rank: int | None
    """While pinned and its current pin is in the person's pin order: its place there, from 0
    (T3 Code's `pinOrderKey`)."""


def listed_placements(
    placements: Sequence[ThreadPlacement], pin_order: Sequence[PinOrderEntry]
) -> list[ListedPlacement]:
    """The person's placements with their pins' places. A place counts only for the pin its
    entry names, so neither a stale order nor one from before an unpin and a new pin brings an
    old place back (Sol, 27 Oct)."""
    ranks = {(entry.thread_id, entry.pinned_at): rank for rank, entry in enumerate(pin_order)}
    return [
        ListedPlacement(
            placement=placement,
            pin_rank=(
                ranks.get((placement.thread_id, placement.pinned_at))
                if placement.pinned_at is not None
                else None
            ),
        )
        for placement in placements
    ]


def placed(
    current: ThreadPlacement,
    event: PlacementEvent,
    *,
    now: datetime,
    snoozed_until: datetime | None,
) -> ThreadPlacement:
    """The placement after `event`. Snoozing needs a time after `now`; nothing else takes one."""
    if (event is PlacementEvent.SNOOZE) != (snoozed_until is not None):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Snoozing needs the time to wake at; nothing else takes one.",
            details={"field": "snoozed_until", "event": event.value},
        )
    if event is PlacementEvent.AUTO_SETTLE and not may_auto_settle(current):
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "Auto-settle takes only an active, unpinned Thread.",
            details={"state": current.state.value, "event": event.value},
        )
    target = PLACEMENT_STATE_MACHINE.apply(current.state, event)
    pinned_at = _pinned_at(current, event, now)
    returned_at = now if event in _RETURNS and current.state is not target else current.returned_at
    match target:
        case PlacementState.ACTIVE:
            return ThreadPlacement(
                thread_id=current.thread_id,
                state=target,
                pinned_at=pinned_at,
                returned_at=returned_at,
            )
        case PlacementState.SETTLED:
            return ThreadPlacement(
                thread_id=current.thread_id,
                state=target,
                settled_at=now,
                returned_at=returned_at,
            )
        case PlacementState.WOKE:
            return ThreadPlacement(
                thread_id=current.thread_id,
                state=target,
                pinned_at=pinned_at,
                snoozed_at=current.snoozed_at,
                snoozed_until=current.snoozed_until,
                woke_at=current.woke_at if current.state is target else now,
                returned_at=returned_at,
            )
        case PlacementState.SNOOZED:
            if current.state is PlacementState.SNOOZED and event is PlacementEvent.UNPIN:
                return ThreadPlacement(
                    thread_id=current.thread_id,
                    state=target,
                    snoozed_at=current.snoozed_at,
                    snoozed_until=current.snoozed_until,
                    returned_at=returned_at,
                )
            if snoozed_until is None or snoozed_until <= now:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "A Thread can only be snoozed until a time in the future.",
                    details={"field": "snoozed_until"},
                )
            return ThreadPlacement(
                thread_id=current.thread_id,
                state=target,
                pinned_at=pinned_at,
                snoozed_at=now,
                snoozed_until=snoozed_until,
                returned_at=returned_at,
            )


def _pinned_at(current: ThreadPlacement, event: PlacementEvent, now: datetime) -> datetime | None:
    """Pinning keeps the first pin time; unpinning, settling and hiding drop it; the rest keep
    it."""
    match event:
        case PlacementEvent.PIN:
            return current.pinned_at or now
        case PlacementEvent.UNPIN | PlacementEvent.SETTLE | PlacementEvent.HIDE:
            return None
        case _:
            return current.pinned_at
