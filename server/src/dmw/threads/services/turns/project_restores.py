"""A restored project's Threads go on (F121). While the project was deleted the runner decided
nothing, so a turn that finished meanwhile left its Thread waiting for its next step; module
A's `ProjectLifecycleChanged` after the restore wakes the runner for each of its Threads not
closed. A restart does the same through the runner's recovery, should the event be missed."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.kernel.events import ProjectLifecycleChanged
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import RemovedProjects
    from dmw.threads.services.turns.wakes import RunnerWakes


@final
class ProjectRestores:
    __slots__ = ("_removed_projects", "_storage", "_wakes")

    def __init__(
        self, wakes: RunnerWakes, storage: ThreadsStorage, removed_projects: RemovedProjects
    ) -> None:
        self._wakes = wakes
        self._storage = storage
        self._removed_projects = removed_projects

    async def on_lifecycle_changed(self, event: ProjectLifecycleChanged) -> None:
        if await self._removed_projects.is_removed(event.project_id):
            return
        # Saved Threads too, as the start's recovery takes every Thread not closed.
        for thread in await self._storage.threads.list_not_closed():
            if thread.project_id == event.project_id:
                self._wakes.wake(thread.thread_id)
