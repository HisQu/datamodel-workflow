"""Projects: create, list and read. The creator becomes the first project administrator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.projects import Membership, Project, ProjectRole
from dmw.accounts.domain.users import AccountRole
from dmw.accounts.service.failures import existing_project
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.persistence.documents import InsertOutcome

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.values import ProjectName
    from dmw.accounts.persistence.storage import AccountsStorage
    from dmw.accounts.ports import Clock
    from dmw.accounts.service.access_control import AccessControl
    from dmw.accounts.service.permission_history import PermissionHistoryService


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectOverview:
    """A project with the project actions the asking principal may take in it."""

    project: Project
    permitted_actions: frozenset[Action]


@final
class ProjectService:
    __slots__ = ("_access", "_clock", "_history", "_storage")

    def __init__(
        self,
        *,
        storage: AccountsStorage,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
    ) -> None:
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history

    async def create(self, principal: Principal, name: ProjectName) -> Project:
        await self._access.require(principal, Action.CREATE_PROJECT, InstallationResource())
        now = self._clock.now()
        project = Project(
            id=ProjectId.generate(), name=name, created_by=principal.user_id, created_at=now
        )
        if await self._storage.projects.insert(project) is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new project ID is not unique.")
        # Without transactions this is a second write. If it fails, the project has no
        # member, and an administrator, who manages every project, adds one.
        await self._storage.memberships.insert(
            Membership(
                project_id=project.id,
                user_id=principal.user_id,
                role=ProjectRole.PROJECT_ADMINISTRATOR,
                added_by=principal.user_id,
                added_at=now,
            )
        )
        await self._history.membership_granted(
            project.id,
            principal.user_id,
            ProjectRole.PROJECT_ADMINISTRATOR,
            actor=principal.user_id,
        )
        return project

    async def list_visible(self, principal: Principal) -> list[Project]:
        """Every project for administrators; the member's own projects for everyone else."""
        if principal.account_role is AccountRole.ADMINISTRATOR:
            return await self._storage.projects.list_by_ids(None)
        return await self._storage.projects.list_by_ids(
            await self._storage.memberships.project_ids_of(principal.user_id)
        )

    async def get(self, principal: Principal, project_id: ProjectId) -> ProjectOverview:
        resource = ProjectResource(project_id)
        await self._access.require(principal, Action.READ_PROJECT, resource)
        project = await existing_project(self._storage.projects, project_id)
        return ProjectOverview(
            project=project,
            permitted_actions=await self._access.permitted_actions(principal, resource),
        )
