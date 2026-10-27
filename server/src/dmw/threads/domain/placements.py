"""Where a Thread sits in one person's Thread list: active, settled or snoozed (F44).

As in T3 Code: settling moves a Thread out of the active list until it is un-settled, and
snoozing hides it until a chosen time. A placement is the person's own; the Thread and the
other participants' lists don't change. A Thread nobody placed is active, so only settled
and snoozed placements are stored.

A snoozed Thread wakes in two ways, as in T3 Code. Its time passes: the web app reads that
from `snoozed_until`, which can't be undone. Or it asks a person for input after the snooze
began: module C records that as `woke` when the entry is appended, so the badge stays until
the person opens the Thread, settles it or snoozes it again.

What can be settled or snoozed follows T3 Code, and Johannes (27 Oct): a working Thread can't
be snoozed ("Working threads are not snoozeable"), nor one waiting for a person's input, and T3
Code's server refuses to settle a running Thread or one with a pending question alike. So no
snooze begins while work runs, and a failed turn has no wake of its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ThreadId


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
    THREAD_ASKED = "thread_asked"
    """The Thread asked a person for input after the snooze began; module C's own event."""


PERSON_PLACEMENT_EVENTS: Final = frozenset(
    {PlacementEvent.SETTLE, PlacementEvent.UNSETTLE, PlacementEvent.SNOOZE, PlacementEvent.WAKE}
)
"""The events a person sends; `thread_asked` comes only from the Thread's log."""


PLACEMENT_STATE_MACHINE: Final = StateMachine[PlacementState, PlacementEvent](
    name="thread_placement",
    transitions=[
        Transition(PlacementState.ACTIVE, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.SNOOZED, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.SETTLED, PlacementEvent.UNSETTLE, PlacementState.ACTIVE),
        Transition(PlacementState.ACTIVE, PlacementEvent.SNOOZE, PlacementState.SNOOZED),
        Transition(PlacementState.SNOOZED, PlacementEvent.SNOOZE, PlacementState.SNOOZED),
        Transition(PlacementState.SNOOZED, PlacementEvent.WAKE, PlacementState.ACTIVE),
        Transition(PlacementState.SNOOZED, PlacementEvent.THREAD_ASKED, PlacementState.WOKE),
        Transition(PlacementState.WOKE, PlacementEvent.WAKE, PlacementState.ACTIVE),
        Transition(PlacementState.WOKE, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.WOKE, PlacementEvent.SNOOZE, PlacementState.SNOOZED),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadPlacement:
    thread_id: ThreadId
    state: PlacementState
    settled_at: datetime | None = None
    snoozed_at: datetime | None = None
    """When the snooze began: a person's input asked for after it wakes the Thread early."""
    snoozed_until: datetime | None = None
    woke_at: datetime | None = None
    """When the Thread asked a person for input, while `woke`."""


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
"""Un-settling and waking take a Thread back to the list, so they stay open at any time."""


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
            "Snoozing needs the time to wake at; settling, un-settling and waking take none.",
            details={"field": "snoozed_until", "event": event.value},
        )
    target = PLACEMENT_STATE_MACHINE.apply(current.state, event)
    match target:
        case PlacementState.ACTIVE:
            return active_placement(current.thread_id)
        case PlacementState.SETTLED:
            return ThreadPlacement(thread_id=current.thread_id, state=target, settled_at=now)
        case PlacementState.WOKE:
            return ThreadPlacement(
                thread_id=current.thread_id,
                state=target,
                snoozed_at=current.snoozed_at,
                snoozed_until=current.snoozed_until,
                woke_at=now,
            )
        case PlacementState.SNOOZED:
            if snoozed_until is None or snoozed_until <= now:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "A Thread can only be snoozed until a time in the future.",
                    details={"field": "snoozed_until"},
                )
            return ThreadPlacement(
                thread_id=current.thread_id,
                state=target,
                snoozed_at=now,
                snoozed_until=snoozed_until,
            )
