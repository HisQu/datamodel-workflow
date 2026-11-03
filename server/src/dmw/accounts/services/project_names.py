"""People's active project names; existing duplicates stay until a name changes.

Without a unique index this is a check before writing, not a cross-process uniqueness
constraint. Deleted projects release their names.

Built provisionally (PRN-01): the orchestrator accepted concurrent collisions for this
small-project-count installation on 3 Nov 2026; a persisted reservation awaits acceptance.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.services.shared_lookups import ResourceKindName, already_exists

if TYPE_CHECKING:
    from dmw.accounts.domain.values import ProjectName
    from dmw.accounts.persistence.ports.projects import ProjectRecords
    from dmw.kernel.ids import ProjectId


async def require_available_project_name(
    projects: ProjectRecords, name: ProjectName, *, excluding: ProjectId | None = None
) -> None:
    for project in await projects.list_in_states({ProjectState.ACTIVE}):
        if not project.installation_owned and project.id != excluding and project.name == name:
            raise already_exists(ResourceKindName.PROJECT, "A project of this name exists already.")
