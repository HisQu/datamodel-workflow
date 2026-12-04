"""Explicit state machines for every status in DMW (ADR-0004).

A status is never set directly. A record moves from one state to the next only by
applying a named event, and only along a transition listed in its machine's table.
Anything else raises `IllegalStateTransitionError`. There is no fallback state.

States and events are `StrEnum`s, so their values are stable strings for storage and APIs.

Example:

    class ReviewState(StrEnum):
        OPEN = "open"
        MERGED = "merged"

    class ReviewEvent(StrEnum):
        MERGE = "merge"

    REVIEW_STATE_MACHINE = StateMachine(
        name="review",
        transitions=[Transition(ReviewState.OPEN, ReviewEvent.MERGE, ReviewState.MERGED)],
    )
    REVIEW_STATE_MACHINE.apply(ReviewState.OPEN, ReviewEvent.MERGE)  # ReviewState.MERGED
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue


@dataclass(frozen=True, slots=True)
class Transition[StateT: StrEnum, EventT: StrEnum]:
    """In state `source`, event `event` leads to state `target`."""

    source: StateT
    event: EventT
    target: StateT


class IllegalStateTransitionError(DmwError):
    """An event was applied in a state whose machine has no transition for it."""

    state_machine_name: Final[str]
    state: Final[StrEnum]
    event: Final[StrEnum]

    def __init__(
        self,
        *,
        state_machine_name: str,
        state: StrEnum,
        event: StrEnum,
        allowed_events: Iterable[StrEnum],
    ) -> None:
        allowed_event_values: list[JsonValue] = [
            allowed_event.value for allowed_event in sorted(allowed_events)
        ]
        super().__init__(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            f"State machine '{state_machine_name}' has no transition for event '{event}' "
            f"in state '{state}'.",
            details={
                "state_machine": state_machine_name,
                "state": state.value,
                "event": event.value,
                "allowed_events": allowed_event_values,
            },
        )
        self.state_machine_name = state_machine_name
        self.state = state
        self.event = event


class StateMachine[StateT: StrEnum, EventT: StrEnum]:
    """An immutable transition table. `apply` is a pure function of state and event."""

    __slots__ = ("_name", "_transitions")

    def __init__(self, *, name: str, transitions: Iterable[Transition[StateT, EventT]]) -> None:
        table: dict[tuple[StateT, EventT], StateT] = {}
        for transition in transitions:
            key = (transition.source, transition.event)
            if key in table:
                raise DmwError(
                    ErrorCode.STATE_MACHINE_DEFINITION_INVALID,
                    f"State machine '{name}' defines event '{transition.event}' "
                    f"twice from state '{transition.source}'.",
                    details={
                        "state_machine": name,
                        "state": transition.source.value,
                        "event": transition.event.value,
                    },
                )
            table[key] = transition.target
        if not table:
            raise DmwError(
                ErrorCode.STATE_MACHINE_DEFINITION_INVALID,
                f"State machine '{name}' has no transitions.",
                details={"state_machine": name},
            )
        self._name: Final = name
        self._transitions: Final[Mapping[tuple[StateT, EventT], StateT]] = MappingProxyType(table)

    @property
    def name(self) -> str:
        return self._name

    def apply(self, state: StateT, event: EventT) -> StateT:
        """The state after `event` in `state`, or `IllegalStateTransitionError`."""
        try:
            return self._transitions[(state, event)]
        except KeyError:
            raise IllegalStateTransitionError(
                state_machine_name=self._name,
                state=state,
                event=event,
                allowed_events=self.allowed_events(state),
            ) from None

    def allowed_events(self, state: StateT) -> frozenset[EventT]:
        """The events `apply` accepts in `state`; empty for a final state."""
        return frozenset(event for (source, event) in self._transitions if source == state)
