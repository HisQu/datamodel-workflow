"""The one owner of whether a connector turn may go out or read its frozen source inputs now:
asked at every send and every read. A deleted project holds it until a restore (F121); a
host who may no longer read the project (`ProjectReaders`) ends it. The order is this one, also
for the person a prompt's earlier results are read for (`reading_refusal`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId, TurnId, UserId
    from dmw.threads.domain.turn_control import ServerEnd
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ProjectReaders, RemovedProjects
    from dmw.threads.services.turns.runner import Runner
    from dmw.threads.services.turns.runner_parts import TurnDispatcher
    from dmw.threads.services.turns.turn_results import TurnResults


class ProjectHeldError(DmwError):
    """The project is deleted: what goes on by itself waits for a restore, and no problem is
    recorded meanwhile, for that or for what a person asks."""

    def __init__(self) -> None:
        super().__init__(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The project is deleted; the turn waits for a restore.",
            details={"resource_kind": "project"},
        )


@final
class TurnAccess:
    __slots__ = ("_hub", "_readers", "_removed", "_results", "_runner", "_storage")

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

    def connect(self, hub: TurnDispatcher, runner: Runner) -> None:
        self._hub, self._runner = hub, runner

    async def held(self, project_id: ProjectId) -> bool:
        return self._removed is not None and await self._removed.is_removed(project_id)

    async def reading_refusal(self, project_id: ProjectId, reader: UserId) -> DmwError | None:
        """Why nothing of the project may be read for `reader` now; `None` if it may. A deleted
        project admits nobody, so a refusal asks once more whether it was deleted meanwhile."""
        # Deleted and restored within one of these questions reads as access lost: a blocked step
        # or a failed unit, which Run, Try again or a new attempt recovers.
        held = await self.held(project_id)
        if not held and await self._readers.may_read(project_id, reader):
            return None
        if held or await self.held(project_id):
            return ProjectHeldError()
        return DmwError(
            ErrorCode.PERMISSION_DENIED,
            "The person this is read for may no longer read this project.",
            details={"reason": "project_access_ended"},
        )

    async def refusal(self, turn_id: TurnId, *, sent_before: bool) -> DmwError | None:
        """Why the turn may not go out or read now; `None` if it may. Without access it ends."""
        turn = await self._storage.turns.find(turn_id)
        if turn is None:
            return None
        error = await self.reading_refusal(turn.project_id, turn.host)
        if error is None or isinstance(error, ProjectHeldError):
            return error
        await self.end(turn, error, sent_before=sent_before)
        return error

    async def end(
        self, turn: TurnRecord, error: DmwError, *, sent_before: bool, end: ServerEnd | None = None
    ) -> None:
        """End a turn that may not or can't go out. One sent before may run already: it is
        cancelled, and its Run goes on. After a first send nothing is decided again, or its
        messages, pending again, would be requested in a loop. Nothing if `end` no longer holds."""
        if self._hub is None or self._runner is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "Turn access is not connected.")
        # The record decides the end's provider contact: `none` only while it is queued.
        if await self._results.fail(turn, error, end=end) is None and end is not None:
            return
        if sent_before:
            if turn.connector_id is not None:
                await self._hub.send_cancel(turn.connector_id, turn.turn_id)
            await self._runner.advance(turn.thread_id)
        else:
            await self._runner.refresh(turn.thread_id)
