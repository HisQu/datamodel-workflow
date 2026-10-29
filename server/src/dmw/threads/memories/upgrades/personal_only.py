"""Memories become personal only (J-01 (a); Johannes, 29 Oct: "Yes a"): each project memory
goes back to its author as a personal memory, and nothing is lost (intent-map IM-ACCOUNT).

It runs at every start (`ThreadsModule.recover`). It removes the retired `scope` from every
memory that still holds one, so each memory is its owner's: the person who kept it, or the
host whose agent saved it. A former project memory keeps its state, passages, Thread and
use, so a proposed one now waits for its author alone. One whose author can no longer read
its project is kept all the same, and named in the report, by memory and project ID, for
the project's administrators. Then it empties `threads_memory_policies`, the retired
project policy for agents' project memories.

The report is logged before anything changes, so a run cut short has named every memory it
went on to change; the next start finishes it. "nothing to upgrade" on every installation is
the signal to delete this package, `persistence/retired_scope.py` and `StoredMemory.scope`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.kernel.ids import MemoryId, ProjectId, UserId
    from dmw.threads.memories.persistence.retired_scope import RetiredMemoryScope, ScopedMemory
    from dmw.threads.ports import MemoryPermissions

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class FormerProjectMemory:
    """A project memory, now its author's, whose author can no longer read the project."""

    memory_id: MemoryId
    project_id: ProjectId


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonalOnlyReport:
    made_personal: int
    """Project memories now their authors' own."""
    authors_gone: tuple[FormerProjectMemory, ...]
    """Of those, the ones whose author can no longer read the project: kept, and named."""
    already_personal: int
    """Personal memories that only lost the retired field."""
    project_policies: int
    """Projects whose retired agent policy for project memories was removed."""

    @property
    def nothing_to_upgrade(self) -> bool:
        return not (self.made_personal or self.already_personal or self.project_policies)


@final
class PersonalOnlyUpgrade:
    __slots__ = ("_permissions", "_retired")

    def __init__(self, retired: RetiredMemoryScope, permissions: MemoryPermissions) -> None:
        self._retired = retired
        self._permissions = permissions

    async def run(self) -> PersonalOnlyReport:
        scoped = await self._retired.scoped_memories()
        former = [memory for memory in scoped if memory.scope == "project"]
        report = PersonalOnlyReport(
            made_personal=len(former),
            authors_gone=await self._authors_gone(former),
            already_personal=len(scoped) - len(former),
            project_policies=await self._retired.project_policies(),
        )
        _log(report)
        for memory in scoped:
            await self._retired.remove_scope(memory)
        await self._retired.remove_project_policies()
        return report

    async def _authors_gone(self, former: list[ScopedMemory]) -> tuple[FormerProjectMemory, ...]:
        reads: dict[tuple[ProjectId, UserId], bool] = {}
        gone: list[FormerProjectMemory] = []
        for memory in former:
            key = (memory.project_id, memory.owner)
            if key not in reads:
                reads[key] = await self._reads(*key)
            if not reads[key]:
                gone.append(FormerProjectMemory(memory.memory_id, memory.project_id))
        return tuple(gone)

    async def _reads(self, project_id: ProjectId, author: UserId) -> bool:
        """Whether the author may still read the project; a project module A no longer
        knows counts as no."""
        try:
            return (await self._permissions.rights(project_id, author)).read
        except DmwError:
            return False


def _log(report: PersonalOnlyReport) -> None:
    for memory in report.authors_gone:
        _logger.warning(
            "Memories personal only: kept a former project memory whose author can no longer "
            "read its project",
            extra=log_fields(memory=str(memory.memory_id), project=str(memory.project_id)),
        )
    _logger.info(
        "Memories personal only: %s",
        "nothing to upgrade" if report.nothing_to_upgrade else "upgraded",
        extra=log_fields(
            made_personal=report.made_personal,
            authors_gone=len(report.authors_gone),
            already_personal=report.already_personal,
            project_policies=report.project_policies,
        ),
    )
