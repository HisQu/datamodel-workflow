"""Projects: create, list and read. The creator becomes the first project administrator
and, where the installation says so, curator of every item kind (`creator_curates`); the
project's first rules are the installation's defaults (ST-1).

Administrators create projects without a limit; members as the installation's settings
allow (J-1, ST-1).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.installation_settings import InstallationSettingName
from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.project_lifecycle import REMOVED_PROJECT_STATES, ProjectState
from dmw.accounts.domain.projects import CurationScope, Membership, Project, ProjectRole
from dmw.accounts.domain.users import AccountRole
from dmw.accounts.services.shared_lookups import existing_project
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.values import ItemKindName, ProjectName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.curators import CuratorService
    from dmw.accounts.services.group_access import GroupAccess
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.project_settings import ProjectSettingsService


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectOverview:
    """A project with the project actions the asking principal may take in it."""

    project: Project
    permitted_actions: frozenset[Action]


@final
class ProjectService:
    __slots__ = (
        "_access",
        "_clock",
        "_curatable_kinds",
        "_curators",
        "_group_access",
        "_history",
        "_installed",
        "_rules",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
        curators: CuratorService,
        installed: InstalledSettings,
        rules: ProjectSettingsService,
        group_access: GroupAccess,
        curatable_kinds: frozenset[ItemKindName],
    ) -> None:
        self._group_access = group_access
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history
        self._curators = curators
        self._installed = installed
        self._rules = rules
        # The kinds module B's and D's items have; A never interprets them.
        self._curatable_kinds = curatable_kinds

    async def create(
        self, principal: Principal, name: ProjectName, *, starts_with_dmw_library: bool = True
    ) -> Project:
        """A new project, administered by its creator; `starts_with_dmw_library` records
        whether they asked for it to start pinning the DMW library (ADR-0037 D2)."""
        installation = await self._installed.current()
        await self._require_project_creation(principal, installation.member_project_limit)
        now = self._clock.now()
        project = Project(
            id=ProjectId.generate(),
            name=name,
            created_by=principal.user_id,
            created_at=now,
            starts_with_dmw_library=starts_with_dmw_library,
        )
        if not await self._storage.projects.insert(project):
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
        await self._rules.record_new_project(project.id, actor=principal.user_id)
        # So that every kind has a curator from the start; the merge rules say whether the
        # creator may merge their own changes (ADR-0028-D7).
        if installation.creator_curates:
            for item_kind in sorted(self._curatable_kinds, key=lambda kind: kind.name):
                await self._curators.grant(
                    project.id,
                    principal.user_id,
                    CurationScope(item_kind, None),
                    actor=principal.user_id,
                )
        return project

    async def _require_project_creation(self, principal: Principal, limit: int | None) -> None:
        """Raise unless the principal may create one more project. The limit is checked,
        then written: two creations at once can pass it by one (no transactions)."""
        if not await self._access.can(principal, Action.CREATE_PROJECT, InstallationResource()):
            raise DmwError(
                ErrorCode.PROJECT_CREATION_NOT_ALLOWED,
                "This installation does not let members create projects.",
                details={"setting": InstallationSettingName.MEMBERS_CREATE_PROJECTS.value},
            )
        if limit is None or principal.account_role is AccountRole.ADMINISTRATOR:
            return
        if await self._storage.projects.count_created_by(principal.user_id) >= limit:
            raise DmwError(
                ErrorCode.PROJECT_LIMIT_REACHED,
                f"A member may create at most {limit} projects.",
                details={
                    "setting": InstallationSettingName.MEMBER_PROJECT_LIMIT.value,
                    "limit": limit,
                },
            )

    async def list_visible(self, principal: Principal) -> list[Project]:
        """Every active project for administrators; for everyone else, the active projects
        they are a member of or one of their groups holds a role in (F18). A deleted project
        is in no one's list (F121). Work in what they may read takes `list_readable`."""
        active = {ProjectState.ACTIVE}
        if principal.account_role is AccountRole.ADMINISTRATOR:
            return await self._storage.projects.list_in_states(active)
        own = await self._storage.memberships.project_ids_of(principal.user_id)
        through_groups = await self._group_access.project_ids_of(principal.user_id)
        return await self._storage.projects.list_in_states(
            active, list(dict.fromkeys(own + through_groups))
        )

    async def list_readable(self, principal: Principal) -> list[Project]:
        """The listed projects the principal may read, as `can` decides (SOT-01). A listed
        project can be unreadable: the DMW core, for anyone but an administrator (F62)."""
        return [
            project
            for project in await self.list_visible(principal)
            if await self._access.can(principal, Action.READ_PROJECT, ProjectResource(project.id))
        ]

    async def is_removed(self, project_id: ProjectId) -> bool:
        """Whether the project is deleted, being purged or purged (F121), for work other
        modules do unasked. Needs no permission."""
        project = await self._storage.projects.find_by_id(project_id)
        return project is not None and project.state in REMOVED_PROJECT_STATES

    async def names(self, project_ids: Iterable[ProjectId]) -> dict[ProjectId, str]:
        """Names of existing projects, for naming a library to a PC owner before its tools
        run there (connector.md TA-2). The caller decides who sees them."""
        projects = await self._storage.projects.list_by_ids(list(project_ids))
        return {project.id: project.name.text for project in projects}

    async def get(self, principal: Principal, project_id: ProjectId) -> ProjectOverview:
        resource = ProjectResource(project_id)
        await self._access.require(principal, Action.READ_PROJECT, resource)
        project = await existing_project(self._storage.projects, project_id)
        return ProjectOverview(
            project=project,
            permitted_actions=await self._access.permitted_actions(principal, resource),
        )
