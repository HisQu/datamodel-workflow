"""Deleting, restoring and purging a project (F121; the states are in
`domain/project_lifecycle.py`).

Deleting needs `delete_project` and the project's exact name typed once more, GitHub's
pattern for deleting a repository. Restoring and purging are administrators'
(`manage_deleted_projects`), and a purge waits for the restore period the installation set
when the project was deleted. Each move is one conditional write, then a line in the
project's history with who and when; without transactions that is a second write, as for
every permission change.

A purge erases first what modules B, C and D hold, through each one's own purger, then the
project's own records here: memberships, curators, groups with their grants, the groups it
includes and its order, invitations, join links, tokens and repository bindings. The project
record and its history stay, so it is known who deleted and purged it.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.project_lifecycle import (
    PROJECT_STATE_MACHINE,
    REMOVED_PROJECT_STATES,
    ProjectDeletion,
    ProjectEvent,
    ProjectState,
    ProjectTransition,
)
from dmw.accounts.domain.values import invalid_value
from dmw.accounts.services.project_names import require_available_project_name
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    existing_project,
    lost_transition_error,
    not_found,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.events import ProjectLifecycleChanged
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.projects import Project
    from dmw.accounts.domain.values import ProjectName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock, ProjectDataPurger
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId

_logger: Final = logging.getLogger(__name__)


@final
class ProjectLifecycle:
    __slots__ = (
        "_access",
        "_clock",
        "_events",
        "_history",
        "_installed",
        "_purgers",
        "_storage",
        "_unpurged",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
        installed: InstalledSettings,
        events: EventBus,
    ) -> None:
        self._events = events
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history
        self._installed = installed
        self._purgers: tuple[ProjectDataPurger, ...] = ()
        self._unpurged: tuple[str, ...] = ()

    def attach_purgers(
        self, purgers: Sequence[ProjectDataPurger], *, unpurged: Sequence[str] = ()
    ) -> None:
        """The other modules' purgers, at composition: A is built before them. `unpurged`
        names the data a module holds for a project with no purger yet; while any is named,
        a purge refuses before it starts, so no project counts as purged with data left."""
        self._purgers = tuple(purgers)
        self._unpurged = tuple(unpurged)

    @property
    def purge_available(self) -> bool:
        """Whether every module that holds project data can purge it."""
        return not self._unpurged

    async def rename(
        self, principal: Principal, project_id: ProjectId, name: ProjectName
    ) -> Project:
        """Whoever may change the project's settings may rename an active project (Johannes,
        25 Nov, B-A: "we shoudn'T block on permissions too much")."""
        await self._access.require(
            principal, Action.MANAGE_PROJECT_SETTINGS, ProjectResource(project_id)
        )
        project = await existing_project(self._storage.projects, project_id)
        if project.name == name:
            return project
        await require_available_project_name(self._storage.projects, name, excluding=project_id)
        renamed = await self._storage.projects.rename(project_id, name)
        if renamed is None:
            raise not_found(ResourceKindName.PROJECT, "This project was deleted.")
        return renamed

    async def delete(
        self, principal: Principal, project_id: ProjectId, *, typed_name: str
    ) -> Project:
        """Delete the project: it leaves every list and nobody may open it until an
        administrator restores it. `typed_name` must be its name exactly."""
        await self._access.require(principal, Action.DELETE_PROJECT, ProjectResource(project_id))
        project = await existing_project(self._storage.projects, project_id)
        _require_typed_name(project, typed_name)
        now = self._clock.now()
        restore_days = (await self._installed.current()).deleted_project_restore_days
        deleted = await self._move(
            project,
            ProjectEvent.DELETE,
            ProjectDeletion(
                deleted_by=principal.user_id,
                deleted_at=now,
                purgeable_from=now + timedelta(days=restore_days),
            ),
            principal,
        )
        await self._announce(deleted)
        return deleted

    async def deleted_projects(self, principal: Principal) -> list[Project]:
        """The deleted, purging and purged projects, oldest first (administrators)."""
        await self._access.require(
            principal, Action.MANAGE_DELETED_PROJECTS, InstallationResource()
        )
        return await self._storage.projects.list_in_states(REMOVED_PROJECT_STATES)

    async def restore(self, principal: Principal, project_id: ProjectId) -> Project:
        """Bring a deleted project back as it was, until it is purged (administrators)."""
        await self._access.require(
            principal, Action.MANAGE_DELETED_PROJECTS, InstallationResource()
        )
        project = await existing_project(self._storage.projects, project_id)
        restored = await self._move(project, ProjectEvent.RESTORE, None, principal)
        await self._announce(restored)
        return restored

    async def purge(
        self, principal: Principal, project_id: ProjectId, *, typed_name: str
    ) -> Project:
        """Erase a deleted project's data for good, once its restore period is over
        (administrators). Run again on a project still `purging`, it finishes a purge cut
        off before."""
        await self._access.require(
            principal, Action.MANAGE_DELETED_PROJECTS, InstallationResource()
        )
        project = await existing_project(self._storage.projects, project_id)
        _require_typed_name(project, typed_name)
        if self._unpurged:
            raise DmwError(
                ErrorCode.PROJECT_PURGE_UNAVAILABLE,
                "Purging isn't built yet for some of the project's data; it stays restorable.",
                details={"data": list(self._unpurged)},
            )
        if project.state is not ProjectState.PURGING:
            project = await self._start_purge(principal, project)
        for purger in self._purgers:
            _logger.info(
                "Purging a project's data",
                extra=log_fields(project_id=str(project_id), data=purger.purged_data),
            )
            await purger.purge_project(project_id)
        await self._purge_own_records(project_id)
        deletion = project.deletion
        if deletion is None:
            raise _without_deletion(project)
        purged = await self._move(
            project,
            ProjectEvent.FINISH_PURGE,
            ProjectDeletion(
                deleted_by=deletion.deleted_by,
                deleted_at=deletion.deleted_at,
                purgeable_from=deletion.purgeable_from,
                purged_by=deletion.purged_by,
                purged_at=self._clock.now(),
            ),
            principal,
        )
        await self._announce(purged)
        return purged

    async def _start_purge(self, principal: Principal, project: Project) -> Project:
        """`deleted` → `purging`, so no restore races the erasing; refused before the
        restore period is over."""
        PROJECT_STATE_MACHINE.apply(project.state, ProjectEvent.START_PURGE)
        deletion = project.deletion
        if deletion is None:
            raise _without_deletion(project)
        if not deletion.purge_due(self._clock.now()):
            raise DmwError(
                ErrorCode.PROJECT_RESTORE_PERIOD_RUNNING,
                "The project can still be restored; it can be purged once its restore "
                "period is over.",
                details={"purgeable_from": deletion.purgeable_from.isoformat()},
            )
        return await self._move(
            project,
            ProjectEvent.START_PURGE,
            ProjectDeletion(
                deleted_by=deletion.deleted_by,
                deleted_at=deletion.deleted_at,
                purgeable_from=deletion.purgeable_from,
                purged_by=principal.user_id,
            ),
            principal,
        )

    async def _purge_own_records(self, project_id: ProjectId) -> None:
        """A's part of the purge; the project record and the history stay."""
        storage = self._storage
        await storage.memberships.delete_all_in(project_id)
        await storage.curator_assignments.delete_all_in(project_id)
        await storage.group_grants.delete_all_in(project_id)
        await storage.group_curations.delete_all_in(project_id)
        for group in await storage.groups.list_project_groups(project_id):
            await storage.group_members.delete_all_in(group.id)
            await storage.groups.delete(group.id)
        await storage.group_permissions.delete_all_in(project_id)
        await storage.group_inclusions.delete_all_in(project_id)
        await storage.group_orders.delete(project_id)
        await storage.invitations.delete_all_in(project_id)
        await storage.join_links.delete_all_in(project_id)
        await storage.access_requests.delete_all_in(project_id)
        await storage.scoped_tokens.delete_all_in(project_id)
        await storage.external_connections.delete_bindings_in(project_id)

    async def _announce(self, moved: Project) -> None:
        """The event other modules follow (module D takes a deleted project's pages out of
        ResearchSpace), then the move's line in the project's history. A line that fails to
        write is written at the next start from the record's transitions."""
        await self._events.publish(ProjectLifecycleChanged(project_id=moved.id))
        await self._history.project_lifecycle_recorded(moved.id, moved.transitions[-1])

    async def _move(
        self,
        project: Project,
        event: ProjectEvent,
        deletion: ProjectDeletion | None,
        principal: Principal,
    ) -> Project:
        """One conditional write, which keeps the move with who and when in the project's
        record; if someone moved the project first, the transition error its state now
        explains."""
        target = PROJECT_STATE_MACHINE.apply(project.state, event)
        moved = await self._storage.projects.change_state(
            project.id,
            expected=project.state,
            target=target,
            deletion=deletion,
            transition=ProjectTransition(
                event=event, actor=principal.user_id, at=self._clock.now()
            ),
        )
        if moved is not None:
            return moved
        current = await existing_project(self._storage.projects, project.id)
        raise lost_transition_error(PROJECT_STATE_MACHINE, current.state, event)


def _require_typed_name(project: Project, typed_name: str) -> None:
    if typed_name != project.name.text:
        raise invalid_value(
            field="typed_name",
            rule="project_name",
            message="Type the project's name exactly as it is shown to confirm.",
        )


def _without_deletion(project: Project) -> DmwError:
    return DmwError(
        ErrorCode.INTERNAL_ERROR,
        f"The {project.state} project has no deletion record.",
        details={"project_id": str(project.id)},
    )
