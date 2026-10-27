"""Where a Thread sits in one person's Thread list: active, settled or snoozed, and pinned or
not (F44).

As in T3 Code: settling moves a Thread out of the active list until it is un-settled, snoozing
hides it until a chosen time, and pinning keeps it at the top. A placement is the person's own;
the Thread and the other participants' lists don't change. A Thread nobody placed is active and
unpinned, so it has no record.

Pins follow T3 Code: pinning un-settles a Thread and ends its snooze; settling unpins it;
snoozing keeps the pin, and the list shows a snoozed Thread under Snoozed until it wakes. A
pin may carry an order key, as T3 Code's dragged pins do: a short lowercase key that sorts
between its neighbours'; pins without one follow, newest Thread first.

A snoozed Thread wakes in two ways. Its time passes: the web app reads that from
`snoozed_until`, which can't be undone. Or the Thread wakes it (Johannes, 27 Oct): it starts
working after the snooze began, which wakes everyone's snooze, or it asks for a person step,
which wakes only the people it asks. Module C records that as `woke` when the entry is
appended, so the badge stays until the person opens the Thread.

What can be settled or snoozed follows T3 Code, and Johannes (27 Oct): a working Thread can't
be snoozed ("Working threads are not snoozeable"), nor one waiting for a person's input, and T3
Code's server refuses to settle a running Thread or one with a pending question alike.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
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
    UNSETTLE = "unsettle"
    SNOOZE = "snooze"
    WAKE = "wake"
    """Ends a snooze early, or dismisses the Woke badge once it has ended."""
    PIN = "pin"
    UNPIN = "unpin"
    THREAD_WOKE = "thread_woke"
    """After the snooze began, the Thread started working or asked this person for a person
    step; module C's own event."""


PERSON_PLACEMENT_EVENTS: Final = frozenset(
    {
        PlacementEvent.SETTLE,
        PlacementEvent.UNSETTLE,
        PlacementEvent.SNOOZE,
        PlacementEvent.WAKE,
        PlacementEvent.PIN,
        PlacementEvent.UNPIN,
    }
)
"""The events a person sends; `thread_woke` comes only from the Thread's log."""


PLACEMENT_STATE_MACHINE: Final = StateMachine[PlacementState, PlacementEvent](
    name="thread_placement",
    transitions=[
        Transition(PlacementState.ACTIVE, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.SNOOZED, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.WOKE, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.SETTLED, PlacementEvent.UNSETTLE, PlacementState.ACTIVE),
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

_RETURNS: Final = frozenset({PlacementEvent.UNSETTLE, PlacementEvent.WAKE, PlacementEvent.PIN})
"""The events that take a Thread from Settled or Snoozed back to the active list."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadPlacement:
    thread_id: ThreadId
    state: PlacementState
    pinned_at: datetime | None = None
    pin_order_key: str | None = None
    """While pinned and dragged into place: the Pinned section sorts by it (T3 Code's
    `pinOrderKey`)."""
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
    """It has an open turn: queued, sent to the connector, running or being cancelled."""
    asks_for_input: bool
    """A person step waits for an answer."""


NEEDS_AN_IDLE_THREAD: Final = frozenset({PlacementEvent.SETTLE, PlacementEvent.SNOOZE})
"""Un-settling, waking and pinning take a Thread back to the list, so they stay open."""


def activity_of(view: PathView) -> ThreadActivity:
    """What the Thread does now, from its folded log (the projection mirrors it)."""
    return ThreadActivity(
        working=view.open_turn is not None, asks_for_input=view.open_human_step is not None
    )


def can_settle_or_snooze(activity: ThreadActivity) -> bool:
    """Neither working nor waiting for a person's input; the Thread list carries it."""
    return not (activity.working or activity.asks_for_input)


def require_idle_for(event: PlacementEvent, activity: ThreadActivity) -> None:
    """A working Thread can't be settled or snoozed (Johannes, 27 Oct; T3 Code), nor one that
    waits for a person's input (T3 Code refuses a pending question alike)."""
    if event not in NEEDS_AN_IDLE_THREAD:
        return
    if activity.working:
        raise DmwError(
            ErrorCode.THREAD_BUSY,
            f"A working Thread can't be {event.value}d. Try again once its turn has ended.",
            details={"reason": "working", "event": event.value},
        )
    if activity.asks_for_input:
        raise DmwError(
            ErrorCode.THREAD_BUSY,
            f"This Thread waits for a person's input and can't be {event.value}d. "
            "Answer the step first.",
            details={"reason": "input", "event": event.value},
        )


def is_pin_order_key(key: str) -> bool:
    """T3 Code's order keys: lowercase letters, not ending in `a` (so one always fits before)."""
    return (
        0 < len(key) <= MAXIMUM_PIN_ORDER_KEY
        and key.isascii()
        and key.isalpha()
        and (key.islower() and not key.endswith("a"))
    )


MAXIMUM_PIN_ORDER_KEY: Final = 64


def placed(
    current: ThreadPlacement,
    event: PlacementEvent,
    *,
    now: datetime,
    snoozed_until: datetime | None,
    pin_order_key: str | None = None,
) -> ThreadPlacement:
    """The placement after `event`. Snoozing needs a time after `now`; nothing else takes one.
    Pinning may name the pin's order key; nothing else takes one."""
    if pin_order_key is not None and (
        event is not PlacementEvent.PIN or not is_pin_order_key(pin_order_key)
    ):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Only pinning takes an order key: lowercase letters, not ending in `a`.",
            details={"field": "pin_order_key", "event": event.value},
        )
    result = _placed(current, event, now=now, snoozed_until=snoozed_until)
    # A pin keeps its order key until it is unpinned or settled, or pinned again with one.
    key = pin_order_key if pin_order_key is not None else current.pin_order_key
    return replace(result, pin_order_key=key if result.pinned_at is not None else None)


def _placed(
    current: ThreadPlacement,
    event: PlacementEvent,
    *,
    now: datetime,
    snoozed_until: datetime | None,
) -> ThreadPlacement:
    if (event is PlacementEvent.SNOOZE) != (snoozed_until is not None):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Snoozing needs the time to wake at; nothing else takes one.",
            details={"field": "snoozed_until", "event": event.value},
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
    """Pinning keeps the first pin time; unpinning and settling drop it; the rest keep it."""
    match event:
        case PlacementEvent.PIN:
            return current.pinned_at or now
        case PlacementEvent.UNPIN | PlacementEvent.SETTLE:
            return None
        case _:
            return current.pinned_at
