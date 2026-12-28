"""How many Runs a project recorded, as aggregate numbers only. Read-only. Used by
`dmw-usage-counts` (dmw.usage_counts); no title, entry or person leaves here."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.domain.run_scope import RunScope
from dmw.threads.persistence.imports import ImportRepository
from dmw.threads.persistence.threads import ThreadRepository

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.persistence.ports import DatabaseConnection


@dataclass(frozen=True, slots=True, kw_only=True)
class RunCounts:
    recorded: int
    """Threads whose projection names a Workflow (`ThreadRepository.count_runs`)."""
    completed: int
    """Of those, the ones that completed their Workflow."""
    imported: int
    """Of those, the ones an import made (a recording or a seed's example Run) rather than a
    person or agent running it on this server."""


async def count_project_runs(connection: DatabaseConnection, project_id: ProjectId) -> RunCounts:
    threads = ThreadRepository(connection)
    imported = await ImportRepository(connection).imported_thread_ids(project_id)
    return RunCounts(
        recorded=await threads.count_runs(project_id),
        completed=await threads.count_runs(project_id, completed_only=True),
        imported=await threads.count_runs(project_id, among=imported) if imported else 0,
    )


async def workflows_run(
    connection: DatabaseConnection, project_id: ProjectId, among: frozenset[ItemId]
) -> frozenset[ItemId]:
    """Of the Workflow items `among`, those a Run of the project was started from, at any of
    their versions (forks and free Threads start none). Read-only, IDs only."""
    if not among:
        return frozenset()
    threads = ThreadRepository(connection)
    runs = RunScope.whole((project_id,))
    return frozenset(
        await threads.recent_workflow_items(project_id, among, runs=runs, limit=len(among))
    )
