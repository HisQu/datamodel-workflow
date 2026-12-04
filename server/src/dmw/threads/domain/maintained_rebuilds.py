"""The rebuild of a change set's maintained items at one head (ADR-0044, package 2): what
module C's runner keeps of it, and how its status moves (`REBUILD_STATE_MACHINE`).

A record is one change set at one head. It runs in one free Thread, hosted by one person;
it requests one turn per item, one at a time; module B commits what they built at that
head. A head that moves, or no longer waits for the rebuild, ends the record: the new head
gets one of its own.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import (
        ChangeSetId,
        CollectionId,
        ItemId,
        ProjectId,
        ThreadId,
        TurnId,
        UserId,
    )
    from dmw.kernel.refs import GitObjectId
    from dmw.threads.domain.turn_entries import RecordedProblem


class RebuildState(StrEnum):
    RUNNING = "running"
    WAITING_FOR_HOST = "waiting_for_host"
    """Its Thread waits for one of the host's connectors to come online."""
    COMMITTED = "committed"
    FAILED = "failed"
    """A turn failed or gave no item; `problem` says why."""
    SUPERSEDED = "superseded"
    """Its change set no longer waits for it at this head: moved, rebuilt, merged, scrapped."""

    @property
    def is_final(self) -> bool:
        return not REBUILD_STATE_MACHINE.allowed_events(self)


class RebuildEvent(StrEnum):
    HOST_ONLINE = "host_online"
    HOST_OFFLINE = "host_offline"
    COMMITTED = "committed"
    FAILED = "failed"
    SUPERSEDED = "superseded"
    HOST_MOVED = "host_moved"
    """"Rebuild on my PC": another member hosts it from now on, in a Thread of theirs."""


REBUILD_STATE_MACHINE: Final = StateMachine[RebuildState, RebuildEvent](
    name="maintained_rebuild",
    transitions=[
        *(
            Transition(state, RebuildEvent.HOST_MOVED, RebuildState.WAITING_FOR_HOST)
            for state in (
                RebuildState.RUNNING,
                RebuildState.WAITING_FOR_HOST,
                RebuildState.FAILED,  # another PC tries again (RA-5)
            )
        ),
        Transition(RebuildState.WAITING_FOR_HOST, RebuildEvent.HOST_ONLINE, RebuildState.RUNNING),
        Transition(RebuildState.RUNNING, RebuildEvent.HOST_OFFLINE, RebuildState.WAITING_FOR_HOST),
        Transition(RebuildState.RUNNING, RebuildEvent.COMMITTED, RebuildState.COMMITTED),
        # A commit made before a stop is found while its record waits (R-INV-3).
        Transition(RebuildState.WAITING_FOR_HOST, RebuildEvent.COMMITTED, RebuildState.COMMITTED),
        Transition(RebuildState.RUNNING, RebuildEvent.FAILED, RebuildState.FAILED),
        # Its host closed its Thread before it ran.
        Transition(RebuildState.WAITING_FOR_HOST, RebuildEvent.FAILED, RebuildState.FAILED),
        Transition(RebuildState.RUNNING, RebuildEvent.SUPERSEDED, RebuildState.SUPERSEDED),
        Transition(RebuildState.WAITING_FOR_HOST, RebuildEvent.SUPERSEDED, RebuildState.SUPERSEDED),
    ],
)


class ItemRebuildState(StrEnum):
    PENDING = "pending"
    """No turn requested for it yet."""
    REQUESTED = "requested"
    BUILT = "built"
    """Its turn gave its output; committed with the others."""


class ItemRebuildEvent(StrEnum):
    REQUESTED = "requested"
    BUILT = "built"
    HOST_MOVED = "host_moved"
    """It runs again in the new host's Thread, which holds no turn of it yet."""


ITEM_REBUILD_STATE_MACHINE: Final = StateMachine[ItemRebuildState, ItemRebuildEvent](
    name="maintained_rebuild_item",
    transitions=[
        Transition(
            ItemRebuildState.PENDING, ItemRebuildEvent.REQUESTED, ItemRebuildState.REQUESTED
        ),
        Transition(ItemRebuildState.REQUESTED, ItemRebuildEvent.BUILT, ItemRebuildState.BUILT),
        *(
            Transition(state, ItemRebuildEvent.HOST_MOVED, ItemRebuildState.PENDING)
            for state in ItemRebuildState
        ),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class RebuildItem:
    role: str
    item_id: ItemId
    step: str
    """The declared step's version, as the declaration names it."""
    output: str
    """The declared output of the step that holds the item."""
    state: ItemRebuildState = ItemRebuildState.PENDING
    turn_id: TurnId | None = None

    def moved(self, event: ItemRebuildEvent, turn_id: TurnId | None = None) -> RebuildItem:
        moved = event is ItemRebuildEvent.HOST_MOVED
        return replace(
            self,
            state=ITEM_REBUILD_STATE_MACHINE.apply(self.state, event),
            turn_id=None if moved else turn_id or self.turn_id,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class MaintainedRebuild:
    change_set_id: ChangeSetId
    head: GitObjectId
    project_id: ProjectId
    collection_id: CollectionId
    host: UserId
    attempt: int
    """Grows when the record moves to another host: each attempt is its own Thread."""
    items: tuple[RebuildItem, ...]
    """In the order their turns run."""
    state: RebuildState
    thread_id: ThreadId | None
    problem: RecordedProblem | None
    """Why it failed, whole (NFR-5): the host PC's own reason, or the output's."""
    created_at: datetime
    revision: int
    """1 when made; each write stores revision + 1 over the one it read."""

    @property
    def key(self) -> str:
        return f"{self.change_set_id}:{self.head}"

    @property
    def thread_key(self) -> str:
        """The Thread's creation key: change set, head and, after the first, the attempt."""
        suffix = f":{self.attempt}" if self.attempt > 1 else ""
        return f"maintained:{self.key}{suffix}"

    @property
    def commit_key(self) -> str:
        """The retry key of module B's commit of what it built."""
        return f"maintained:{self.key}"

    def moved(
        self, event: RebuildEvent, problem: RecordedProblem | None = None
    ) -> MaintainedRebuild:
        return replace(self, state=REBUILD_STATE_MACHINE.apply(self.state, event), problem=problem)

    def hosted_by(self, host: UserId) -> MaintainedRebuild:
        """The next attempt, hosted by `host`: a Thread of its own, every item to run there."""
        return replace(
            self.moved(RebuildEvent.HOST_MOVED),
            host=host,
            attempt=self.attempt + 1,
            thread_id=None,
            items=tuple(item.moved(ItemRebuildEvent.HOST_MOVED) for item in self.items),
        )

    def with_item(self, item: RebuildItem) -> MaintainedRebuild:
        return replace(
            self,
            items=tuple(item if each.item_id == item.item_id else each for each in self.items),
        )
