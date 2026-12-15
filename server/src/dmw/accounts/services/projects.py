"""Projects: create, list and read. A new project starts with its starter groups; its creator
joins Administrators and, where the installation says so, Curators (`creator_curates`, GS-5).
The project's first rules are the installation's defaults (ST-1).

Administrators create projects without a limit; members as the installation's settings
allow (J-1, ST-1), and not while the data volume is below its floor (`DataVolume`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.installation_settings import InstallationSettingName
from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.project_lifecycle import REMOVED_PROJECT_STATES, ProjectState
from dmw.accounts.domain.projects import Project
from dmw.accounts.domain.users import AccountRole
from dmw.accounts.services.project_names import require_available_project_name
from dmw.accounts.services.shared_lookups import existing_project
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.access_remedies import AccessAction
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.values import ProjectName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_groups.starter import StarterGroups
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.accounts.services.project_settings import ProjectSettingsService
    from dmw.kernel.data_volume import DataVolume


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectOverview:
    """A project with the project actions the asking principal may take in it, and why not
    the others (SOT-02)."""

    project: Project
    decisions: tuple[AccessAction, ...]

    @property
    def permitted_actions(self) -> frozenset[Action]:
        return frozenset(decision.action for decision in self.decisions if decision.allowed)


@final
class ProjectService:
    __slots__ = (
        "_access",
        "_clock",
        "_installed",
        "_reader",
        "_rules",
        "_starter",
        "_storage",
        "_volume",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        clock: Clock,
        installed: InstalledSettings,
        rules: ProjectSettingsService,
        starter: StarterGroups,
        reader: PermissionReader,
        volume: DataVolume,
    ) -> None:
        self._volume = volume
        self._storage = storage
        self._access = access
        self._clock = clock
        self._installed = installed
        self._rules = rules
        self._starter = starter
        self._reader = reader

    async def create(
        self,
        principal: Principal,
        name: ProjectName,
        *,
        starts_with_dmw_library: bool = True,
        installation_owned: bool = False,
    ) -> Project:
        """A new project, administered by its creator; `starts_with_dmw_library` records
        whether they asked for it to start pinning the DMW library (ADR-0037 D2).
        `installation_owned` is requested only by InstallationService; HTTP creation cannot
        set it. Its name is outside people's namespace (built provisionally, 3 Nov)."""
        installation = await self._installed.current()
        await self._require_project_creation(principal, installation.member_project_limit)
        if not installation_owned:
            await require_available_project_name(self._storage.projects, name)
        now = self._clock.now()
        project = Project(
            id=ProjectId.generate(),
            name=name,
            created_by=principal.user_id,
            created_at=now,
            installation_owned=installation_owned,
            starts_with_dmw_library=starts_with_dmw_library,
        )
        if not await self._storage.projects.insert(project):
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A new project ID is not unique.")
        # So that every kind has a curator from the start, the creator may join Curators; the
        # merge rules say whether they may merge their own changes (ADR-0028-D7).
        await self._starter.make(
            project.id, creator=principal.user_id, creator_curates=installation.creator_curates
        )
        await self._rules.record_new_project(project.id, actor=principal.user_id)
        return project

    async def _require_project_creation(self, principal: Principal, limit: int | None) -> None:
        """Raise unless the principal may create one more project. The limit is checked,
        then written: two creations at once can pass it by one (no transactions)."""
        refused = await self._access.refusal_details(
            principal, Action.CREATE_PROJECT, InstallationResource()
        )
        if refused is not None:
            raise DmwError(
                ErrorCode.PROJECT_CREATION_NOT_ALLOWED,
                "You may not create projects here.",
                details=refused,
            )
        if principal.account_role is AccountRole.ADMINISTRATOR:
            return
        self._volume.require_room()
        if limit is None:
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
        one of their groups lets them view. A deleted project is in no one's list (F121).
        Work in what they may read takes `list_readable`."""
        active = {ProjectState.ACTIVE}
        if principal.account_role.lists_every_project:
            return await self._storage.projects.list_in_states(active)
        viewable = await self._reader.viewable_projects(principal.user_id)
        return await self._storage.projects.list_in_states(active, sorted(viewable, key=str))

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
            decisions=tuple(await self._access.served_decisions(principal, resource)),
        )
