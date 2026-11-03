"""The one owner of whether a connector turn may go out or read its frozen source inputs now:
asked at every send and every read. A deleted project holds it until a restore (F121); a
host who may no longer read the project (`ProjectReaders`) ends it. The order is this one."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId, TurnId
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ProjectReaders, RemovedProjects
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.runner_parts import TurnDispatcher
    from dmw.threads.services.turns.turn_results import TurnResults
    from dmw.threads.services.turns.wakes import RunnerWakes


@final
class TurnAccess:
    __slots__ = ("_hub", "_readers", "_removed", "_results", "_runner", "_storage", "_wakes")

    def __init__(
        self,
        readers: ProjectReaders,
        storage: ThreadsStorage,
        results: TurnResults,
        removed: RemovedProjects | None = None,
    ) -> None:
        self._readers = readers
        self._storage = storage
        self._results = results
        self._removed = removed
        self._hub: TurnDispatcher | None = None
        self._runner: Runner | None = None
        self._wakes: RunnerWakes | None = None

    def connect(self, hub: TurnDispatcher, runner: Runner, wakes: RunnerWakes) -> None:
        self._hub, self._runner, self._wakes = hub, runner, wakes

    async def held(self, project_id: ProjectId) -> bool:
        return self._removed is not None and await self._removed.is_removed(project_id)

    async def refusal(self, turn_id: TurnId, *, sent_before: bool) -> DmwError | None:
        """Why the turn may not go out or read now; `None` if it may. One sent before may run
        already: it is cancelled, and its Run goes on. After a first send nothing is decided
        again, or its messages, pending again, would be requested in a loop."""
        turn = await self._storage.turns.find(turn_id)
        if turn is None:
            return None
        if await self.held(turn.project_id):
            return DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project is deleted; the turn waits for a restore.",
                details={"resource_kind": "project"},
            )
        if await self._readers.may_read(turn.project_id, turn.host):
            return None
        if self._hub is None or self._runner is None or self._wakes is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "Turn access is not connected.")
        error = DmwError(
            ErrorCode.PERMISSION_DENIED,
            "The turn's host may no longer read this project, so the turn ended.",
            details={"reason": "project_access_ended"},
        )
        # The record decides the end's provider contact: `none` only while it is queued.
        await self._results.fail(turn, error)
        if sent_before:
            if turn.connector_id is not None:
                await self._hub.send_cancel(turn.connector_id, turn.turn_id)
            self._wakes.wake(turn.thread_id)
        else:
            await self._runner.refresh(turn.thread_id)
        return error
