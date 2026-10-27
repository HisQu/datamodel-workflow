"""The state machine of a memory (memory.md MEM-5; ADR-0004).

A memory moves only by a named event along a listed transition, written as a conditional
update on the state the writer read. Deleting is not a transition: the record goes.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.kernel.state_machine import StateMachine, Transition


class MemoryState(StrEnum):
    PROPOSED = "proposed"
    """An agent saved it under the `confirm` policy; a person confirms or discards it."""
    ACTIVE = "active"
    STALE = "stale"
    """The cleanup found it unused; its owner keeps or retires it, or it retires itself."""
    RETIRED = "retired"
    """Not offered to agents, kept a while so a mistake can be undone."""
    DISCARDED = "discarded"
    """A proposal nobody wanted, kept until the purge."""

    @property
    def is_offered(self) -> bool:
        """Agents see it in the index, in search and in reads (invariant 4)."""
        return self in _OFFERED_STATES


_OFFERED_STATES: Final = frozenset({MemoryState.ACTIVE, MemoryState.STALE})
OFFERED_STATES: Final = tuple(sorted(_OFFERED_STATES))


class MemoryEvent(StrEnum):
    CONFIRM = "confirm"
    DISCARD = "discard"
    EXPIRE = "expire"
    """A proposal nobody answered within `proposal_expiry_days`."""
    FLAG_STALE = "flag_stale"
    KEEP = "keep"
    """The owner keeps a stale memory."""
    USE = "use"
    """An agent read a stale memory: it is in use again."""
    RETIRE = "retire"
    REPLACE = "replace"
    """A memory that names it in `replaces` became active."""
    RESTORE = "restore"
    EDIT = "edit"
    """Its title or note changes; the state stays (ADR-0031 D5, built provisionally)."""


MEMORY_STATE_MACHINE: Final = StateMachine[MemoryState, MemoryEvent](
    name="memory",
    transitions=[
        Transition(MemoryState.PROPOSED, MemoryEvent.CONFIRM, MemoryState.ACTIVE),
        Transition(MemoryState.PROPOSED, MemoryEvent.DISCARD, MemoryState.DISCARDED),
        Transition(MemoryState.PROPOSED, MemoryEvent.EXPIRE, MemoryState.DISCARDED),
        Transition(MemoryState.ACTIVE, MemoryEvent.FLAG_STALE, MemoryState.STALE),
        Transition(MemoryState.STALE, MemoryEvent.KEEP, MemoryState.ACTIVE),
        Transition(MemoryState.STALE, MemoryEvent.USE, MemoryState.ACTIVE),
        Transition(MemoryState.ACTIVE, MemoryEvent.RETIRE, MemoryState.RETIRED),
        Transition(MemoryState.STALE, MemoryEvent.RETIRE, MemoryState.RETIRED),
        Transition(MemoryState.ACTIVE, MemoryEvent.REPLACE, MemoryState.RETIRED),
        Transition(MemoryState.STALE, MemoryEvent.REPLACE, MemoryState.RETIRED),
        Transition(MemoryState.RETIRED, MemoryEvent.RESTORE, MemoryState.ACTIVE),
        Transition(MemoryState.PROPOSED, MemoryEvent.EDIT, MemoryState.PROPOSED),
        Transition(MemoryState.ACTIVE, MemoryEvent.EDIT, MemoryState.ACTIVE),
        Transition(MemoryState.STALE, MemoryEvent.EDIT, MemoryState.STALE),
    ],
)
