"""Where a Thread sits in one person's Thread list: active, settled or snoozed (F44).

As in T3 Code: settling moves a Thread out of the active list until it is un-settled, and
snoozing hides it until a chosen time. A placement is the person's own; the Thread and the
other participants' lists don't change. A Thread nobody placed is active, so only settled
and snoozed placements are stored.

Whether a snoozed Thread has woken (its time passed, or it asks for input or failed since)
is read where the list's status is folded, in the web app: the placement only says when.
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


class PlacementEvent(StrEnum):
    SETTLE = "settle"
    UNSETTLE = "unsettle"
    SNOOZE = "snooze"
    WAKE = "wake"
    """Ends a snooze early, or dismisses the Woke badge once it has ended."""


PLACEMENT_STATE_MACHINE: Final = StateMachine[PlacementState, PlacementEvent](
    name="thread_placement",
    transitions=[
        Transition(PlacementState.ACTIVE, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.SNOOZED, PlacementEvent.SETTLE, PlacementState.SETTLED),
        Transition(PlacementState.SETTLED, PlacementEvent.UNSETTLE, PlacementState.ACTIVE),
        Transition(PlacementState.ACTIVE, PlacementEvent.SNOOZE, PlacementState.SNOOZED),
        Transition(PlacementState.SNOOZED, PlacementEvent.SNOOZE, PlacementState.SNOOZED),
        Transition(PlacementState.SNOOZED, PlacementEvent.WAKE, PlacementState.ACTIVE),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ThreadPlacement:
    thread_id: ThreadId
    state: PlacementState
    settled_at: datetime | None = None
    snoozed_at: datetime | None = None
    """When the snooze began: input asked for or a failure after it wakes the Thread early."""
    snoozed_until: datetime | None = None


def active_placement(thread_id: ThreadId) -> ThreadPlacement:
    return ThreadPlacement(thread_id=thread_id, state=PlacementState.ACTIVE)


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
