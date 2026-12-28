"""Which Runs a person's placements may name, as `RunVisibility` decides it: the list asks each
time, auto-settle at most once a minute for a person and project."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final, final

from dmw.threads.services.run_visibility import RunVisibility

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.run_scope import RunScope
    from dmw.threads.ports import PeoplePermissions
    from dmw.threads.services.dependencies import ServiceContext

REMEMBERED_FOR: Final = timedelta(minutes=1)


@final
class PlacementScopes:
    __slots__ = ("_context", "_remembered", "_visibility")

    def __init__(self, context: ServiceContext, permissions: PeoplePermissions | None) -> None:
        self._context = context
        self._visibility = RunVisibility(context.storage, permissions)
        self._remembered: dict[tuple[UserId, ProjectId], tuple[datetime, RunScope]] = {}

    async def read_now(self, person: UserId, project_id: ProjectId) -> RunScope:
        return await self._visibility.scope(person, (project_id,))

    async def read_lately(self, person: UserId, project_id: ProjectId) -> RunScope:
        """The person's scope, up to a minute old. For auto-settle alone: others' quiet Runs stay
        on its page round after round, as no place is written for them. An old answer is safe
        there, because the list asks anew (`read_now`): it can place a Run the person lost within
        the minute, which the list hides, or place one they joined a minute late, where
        auto-settle times are days."""
        now = self._context.now()
        self._remembered = {
            key: (asked_at, runs)
            for key, (asked_at, runs) in self._remembered.items()
            if timedelta(0) <= now - asked_at < REMEMBERED_FOR
        }
        remembered = self._remembered.get((person, project_id))
        if remembered is not None:
            return remembered[1]
        runs = await self.read_now(person, project_id)
        self._remembered[person, project_id] = (now, runs)
        return runs
