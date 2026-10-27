"""Settling and snoozing Threads in one person's list (F44), as T3 Code does.

A placement is the person's own: the routes check that they may read the Thread's project,
and nothing here touches the Thread or its log.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.threads.domain.placements import placed

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.placements import PlacementEvent, ThreadPlacement
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext


@final
class ThreadPlacements:
    __slots__ = ("_context",)

    def __init__(self, context: ServiceContext) -> None:
        self._context = context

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
        repository = self._context.storage.placements
        current = await repository.find(user_id, thread.thread_id)
        placement = placed(current, event, now=self._context.now(), snoozed_until=snoozed_until)
        await repository.save(user_id, thread.project_id, placement)
        return placement
