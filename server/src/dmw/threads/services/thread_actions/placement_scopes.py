"""Which Runs a person's placements may name, as `RunVisibility` decides it: the list asks each
time, auto-settle at most once a minute of someone who doesn't read others' Runs."""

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
        """The person's scope, for auto-settle alone: asked at most once a minute of someone who
        doesn't read others' Runs. Those stay on its page round after round, as no place is
        written for them, so the question would never end. An answer a minute old is safe there:
        at worst a Run they joined is placed in a later round, where auto-settle times are days,
        and the list asks anew (`read_now`). Someone who reads every Run is asked in each round
        that settles some, which ends as the places are written."""
        remembered = self._remembered.get((person, project_id))
        if remembered is not None and monotonic() - remembered[0] < REMEMBERED_SECONDS:
            return remembered[1]
        asked_at = monotonic()
        runs = await self.read_now(person, project_id)
        # A list of Runs can't grow while it is remembered. "Reads every Run" would also answer
        # for Runs that didn't exist when it was given, such as an import with old times.
        if project_id not in runs.whole_projects:
            self._remembered[person, project_id] = (asked_at, runs)
        return runs
