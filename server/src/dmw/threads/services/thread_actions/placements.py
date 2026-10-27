"""Settling and snoozing Threads in one person's list (F44), as T3 Code does.

A placement is the person's own: the routes check that they may read the Thread's project,
and nothing here touches the Thread or its log. Only a Thread that neither works nor waits for
a person's input can be snoozed; the log wakes a snooze early when it asks a person for
input after the snooze began (T3 Code's rule). Each write is
announced afterwards (`ThreadPlacementChanged`), so the people's open lists read it again
over the live socket, whatever else arrived meanwhile.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.threads.domain.entries import EntryKind
from dmw.threads.domain.placements import (
    PlacementEvent,
    ThreadActivity,
    placed,
    require_snoozable,
)
from dmw.threads.events import ThreadPlacementChanged

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext


@final
class ThreadPlacements:
    __slots__ = ("_context", "_events")

    def __init__(self, context: ServiceContext, events: EventBus) -> None:
        self._context = context
        self._events = events

    async def of_project(self, user_id: UserId, project_id: ProjectId) -> list[ThreadPlacement]:
        """The person's settled and snoozed Threads in the project; the others are active."""
        return await self._context.storage.placements.of_project(user_id, project_id)

    async def place(
        self,
        user_id: UserId,
        thread: ThreadRecord,
        event: PlacementEvent,
        *,
        snoozed_until: datetime | None,
    ) -> ThreadPlacement:
        if event is PlacementEvent.SNOOZE:
            require_snoozable(
                ThreadActivity(
                    working=thread.open_turn_id is not None,
                    asks_for_input=thread.open_human_step_entry is not None,
                )
            )
        repository = self._context.storage.placements
        current = await repository.find(user_id, thread.thread_id)
        placement = placed(current, event, now=self._context.now(), snoozed_until=snoozed_until)
        await repository.save(user_id, thread.project_id, placement)
        await self._events.publish(
            ThreadPlacementChanged(
                thread_id=thread.thread_id, project_id=thread.project_id, user_ids=(user_id,)
            )
        )
        return placement

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        """An entry that asks a person for input wakes the Thread's snoozes."""
        if event.imported_example:
            return
        stored = await self._context.storage.entries.find(event.thread_id, event.number)
        if stored is None or not wakes_snoozes(stored.entry()):
            return
        woken = await self._context.storage.placements.wake_snoozed(event.thread_id, stored.at)
        if woken:
            await self._events.publish(
                ThreadPlacementChanged(
                    thread_id=event.thread_id, project_id=event.project_id, user_ids=tuple(woken)
                )
            )


def wakes_snoozes(entry: ThreadEntry) -> bool:
    """A person step asked for. A snoozed Thread doesn't work (it couldn't be snoozed while
    working), so no turn of its own can fail and wake it."""
    return entry.kind is EntryKind.HUMAN_STEP_REQUESTED
