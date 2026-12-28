"""Which Runs a person's placements may name, as `RunVisibility` decides it: the list asks each
time, auto-settle at most once a minute for a person and project."""

from __future__ import annotations

from time import monotonic
from typing import TYPE_CHECKING, Final, final

from dmw.threads.services.run_visibility import RunVisibility

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.run_scope import RunScope
    from dmw.threads.ports import PeoplePermissions
    from dmw.threads.services.dependencies import ServiceContext

REMEMBERED_SECONDS: Final = 60


@final
class PlacementScopes:
    __slots__ = ("_remembered", "_visibility")

    def __init__(self, context: ServiceContext, permissions: PeoplePermissions | None) -> None:
        self._visibility = RunVisibility(context.storage, permissions)
        self._remembered: dict[tuple[UserId, ProjectId], tuple[float, RunScope]] = {}

    async def read_now(self, person: UserId, project_id: ProjectId) -> RunScope:
        return await self._visibility.scope(person, (project_id,))

    def forget_old(self) -> None:
        """As each auto-settle round starts, so nothing is kept for someone who left it."""
        oldest = monotonic() - REMEMBERED_SECONDS
        self._remembered = {
            key: (asked_at, runs)
            for key, (asked_at, runs) in self._remembered.items()
            if asked_at > oldest
        }

    async def read_lately(self, person: UserId, project_id: ProjectId) -> RunScope:
        """The person's scope, asked within the last minute. For auto-settle alone: others' quiet
        Runs stay on its page round after round, as no place is written for them. An old answer
        is safe there, because the list asks anew (`read_now`): it can place a Run the person
        lost within the minute, which the list hides and whose notice names only the project, or
        place one they joined a minute late, where auto-settle times are days."""
        key = (person, project_id)
        if key not in self._remembered:
            self._remembered[key] = (monotonic(), await self.read_now(person, project_id))
        return self._remembered[key][1]
