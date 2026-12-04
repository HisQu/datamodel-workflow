"""The steps of the `memory-cleanup` Workflow, one stateless operation each (memory.md MEM-6).

Each takes its period as a parameter, so the Workflow's tool steps decide the rules. Until
the Workflow ships as library data, **Run cleanup now** runs them in order with the
configured defaults.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.memories.domain.states import MEMORY_STATE_MACHINE, MemoryEvent, MemoryState

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from datetime import datetime

    from dmw.kernel.config import MemorySettings
    from dmw.kernel.ids import ProjectId
    from dmw.threads.memories.domain.memory import Memory
    from dmw.threads.memories.persistence.storage import MemoryStorage


@dataclass(frozen=True, slots=True)
class CleanupReport:
    flagged: int
    retired: int
    expired: int
    purged: int


@final
class MemoryCleanup:
    __slots__ = ("_now", "_settings", "_storage")

    def __init__(
        self, storage: MemoryStorage, settings: MemorySettings, *, now: Callable[[], datetime]
    ) -> None:
        self._storage = storage
        self._settings = settings
        self._now = now

    async def flag_unused(self, project_id: ProjectId, *, stale_after_days: int) -> int:
        """Step 1: active memories unused (or never used, since creation) for the period."""
        before = self._now() - _days(stale_after_days)
        unused = await self._storage.memories.unused_since(project_id, before)
        return await self._move_all(unused, MemoryEvent.FLAG_STALE)

    async def retire_stale(self, project_id: ProjectId, *, grace_days: int) -> int:
        """Step 3: memories still stale after the grace period."""
        before = self._now() - _days(grace_days)
        stale = await self._storage.memories.in_state_since(
            project_id, MemoryState.STALE, before, field="stale_since"
        )
        return await self._move_all(stale, MemoryEvent.RETIRE)

    async def expire_proposals(self, project_id: ProjectId, *, proposal_expiry_days: int) -> int:
        """Step 4: proposals nobody answered."""
        before = self._now() - _days(proposal_expiry_days)
        waiting = await self._storage.memories.in_state_since(
            project_id, MemoryState.PROPOSED, before, field="created_at"
        )
        return await self._move_all(waiting, MemoryEvent.EXPIRE)

    async def purge(self, project_id: ProjectId, *, retention_days: int) -> int:
        """Step 5: retired and discarded memories past retention leave no record."""
        return await self._storage.memories.purge(project_id, self._now() - _days(retention_days))

    async def run_now(self, project_id: ProjectId) -> CleanupReport:
        """Every step in order, with the configured periods. The human step (2) is the
        catalogue's stale filter, answered whenever the owner looks."""
        settings = self._settings
        return CleanupReport(
            flagged=await self.flag_unused(project_id, stale_after_days=settings.stale_after_days),
            retired=await self.retire_stale(project_id, grace_days=settings.grace_days),
            expired=await self.expire_proposals(
                project_id, proposal_expiry_days=settings.proposal_expiry_days
            ),
            purged=await self.purge(project_id, retention_days=settings.retention_days),
        )

    async def _move_all(self, memories: Sequence[Memory], event: MemoryEvent) -> int:
        """Move each memory the step found; one that moved meanwhile is left alone."""
        moved = 0
        for memory in memories:
            target = MEMORY_STATE_MACHINE.apply(memory.state, event)
            if await self._storage.memories.move(
                memory, event, target, actor=None, now=self._now()
            ):
                moved += 1
        return moved


def _days(days: int) -> timedelta:
    if days < 1:
        raise DmwError(
            ErrorCode.INVALID_VALUE, "A cleanup period is at least one day.", details={"days": days}
        )
    return timedelta(days=days)
