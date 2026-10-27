"""Settling, snoozing and pinning Threads in one person's list (F44), as T3 Code does.

A placement is the person's own: the routes check that they may read the Thread's project,
and nothing here touches the Thread or its log. Only a Thread that neither works nor waits for
a person's input can be settled or snoozed. The log wakes a snooze early (Johannes, 27 Oct):
work that starts after the snooze began wakes everyone's snooze of the Thread; a person step
asked for wakes only the snoozes of the people who may answer it (`PersonStepAudience`). Each
write is announced afterwards (`ThreadPlacementChanged`), so the people's open lists read it
again over the live socket, whatever else arrived meanwhile.
"""

from __future__ import annotations

import logging
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import EntryKind, HumanStepRequestedPayload
from dmw.threads.domain.placements import placed, require_idle_for
from dmw.threads.events import ThreadPlacementChanged
from dmw.threads.services.turns.review_subjects import (
    REVIEW_CHANGE_SET_RESPONSE,
    reviewed_change_set,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content.public.project import ItemLocation
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.placements import PlacementEvent, ThreadPlacement
    from dmw.threads.events import ThreadEntryAppended
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.ports import PersonStepAudience
    from dmw.threads.services.dependencies import ServiceContext

_logger: Final = logging.getLogger(__name__)


class SnoozeWake(StrEnum):
    """Whose snoozes an entry wakes."""

    EVERYONE = "everyone"
    """Work started: a turn was requested, by a message, an automatic step or the host's
    connector coming back to a due step."""
    ASKED = "asked"
    """A person step was asked for: the people who may answer it."""


def snooze_wake_of(entry: ThreadEntry) -> SnoozeWake | None:
    """Which snoozes `entry` wakes, if any. A turn's end wakes none: its start already did."""
    match entry.kind:
        case EntryKind.TURN_REQUESTED | EntryKind.TOOL_TURN_REQUESTED:
            return SnoozeWake.EVERYONE
        case EntryKind.HUMAN_STEP_REQUESTED:
            return SnoozeWake.ASKED
        case _:
            return None


@final
class ThreadPlacements:
    __slots__ = ("_audience", "_context", "_events")

    def __init__(
        self,
        context: ServiceContext,
        events: EventBus,
        audience: PersonStepAudience | None = None,
    ) -> None:
        self._context = context
        self._events = events
        self._audience = audience

    async def of_project(self, user_id: UserId, project_id: ProjectId) -> list[ThreadPlacement]:
        """The person's placed Threads in the project; the others are active and unpinned."""
        return await self._context.storage.placements.of_project(user_id, project_id)

    async def place(
        self,
        user_id: UserId,
        thread: ThreadRecord,
        event: PlacementEvent,
        *,
        snoozed_until: datetime | None,
    ) -> ThreadPlacement:
        # Read now, inside module C, not the record the route checked access on (Sol S2).
        current_record = await self._context.storage.threads.find(thread.thread_id)
        require_idle_for(event, (current_record or thread).activity())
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
        """Work starting, or a person step asked for, wakes snoozes begun before the entry."""
        if event.imported_example:
            return
        stored = await self._context.storage.entries.find(event.thread_id, event.number)
        if stored is None:
            return
        entry = stored.entry()
        repository = self._context.storage.placements
        only: frozenset[UserId] | None = None
        match snooze_wake_of(entry):
            case None:
                return
            case SnoozeWake.EVERYONE:
                only = None
            case SnoozeWake.ASKED:
                snoozing = await repository.snoozing(event.thread_id, stored.at)
                if not snoozing:
                    return
                only = await self._asked(event.project_id, entry, snoozing)
                if not only:
                    return
        woken = await repository.wake_snoozed(event.thread_id, stored.at, only=only)
        if woken:
            await self._events.publish(
                ThreadPlacementChanged(
                    thread_id=event.thread_id, project_id=event.project_id, user_ids=tuple(woken)
                )
            )

    async def _asked(
        self, project_id: ProjectId, entry: ThreadEntry, snoozing: Sequence[UserId]
    ) -> frozenset[UserId]:
        """Who among `snoozing` may answer the person step `entry` asks for. Without module A's
        answers connected (some tests build module C alone), everyone snoozing is asked."""
        if self._audience is None:
            return frozenset(snoozing)
        return await self._audience.who_may_answer(
            project_id, snoozing, await self._reviewed_items(project_id, entry)
        )

    async def _reviewed_items(
        self, project_id: ProjectId, entry: ThreadEntry
    ) -> Sequence[ItemLocation] | None:
        """For a change set review, the items it touches; `None` for any other person step."""
        request = entry.payload
        if (
            not isinstance(request, HumanStepRequestedPayload)
            or request.response.get("kind") != REVIEW_CHANGE_SET_RESPONSE
        ):
            return None
        reviewed = request.reviewed_input()
        content = self._context.content
        try:
            change_set_id = await reviewed_change_set(
                content, project_id, reviewed.value if reviewed is not None else None
            )
        except DmwError:
            # The review shows no project change set (its own step reports that); nobody
            # curates anything in it, so nobody is asked by curation.
            _logger.info("A review step names no project change set; no snooze wakes for it")
            return ()
        return await content.project_change_sets.touched_items(change_set_id)
