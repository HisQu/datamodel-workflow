"""`LegacyAccessControl`: the permission check before groups as permission sets, kept only
for the migration's proof (`domain/legacy_permissions.py`). It looks up a principal's project
access (their own membership and the roles their groups hold, F18), the project's rules and
the principal's groups where an action depends on them (F17, MA-C4), the installation's member
permissions (ST-1), whether the project is the installation's core (ADR-0037 D5) and whether it
is deleted (F121), and asks the pure `can`."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import strongest_role
from dmw.accounts.domain.legacy_permissions import (
    GROUP_RULED_ACTIONS,
    RULED_ACTIONS,
    MemberPermissions,
    ProjectAccess,
    can,
)
from dmw.accounts.domain.permissions import (
    Action,
    InstallationResource,
    ItemResource,
    ProjectResource,
    project_id_of,
)
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.domain.projects import CurationScope

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal, Resource
    from dmw.accounts.domain.projects import Project
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.persistence.ports.projects import (
        CuratorAssignmentRecords,
        MembershipRecords,
        ProjectRecords,
    )
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.legacy.group_access import GroupAccess
    from dmw.accounts.services.rules_in_force import RulesInForce
    from dmw.kernel.ids import ProjectId, UserId


@final
class LegacyAccessControl:
    __slots__ = (
        "_curator_assignments",
        "_groups",
        "_installation",
        "_installed",
        "_memberships",
        "_projects",
        "_rules",
        "_users",
    )

    def __init__(  # noqa: PLR0913 - the repositories and services it reads
        self,
        memberships: MembershipRecords,
        curator_assignments: CuratorAssignmentRecords,
        installed: InstalledSettings,
        rules: RulesInForce,
        groups: GroupAccess,
        *,
        projects: ProjectRecords,
        users: UserRecords,
    ) -> None:
        self._projects = projects
        self._users = users
        self._installation: UserId | None = None
        self._groups = groups
        self._memberships = memberships
        self._curator_assignments = curator_assignments
        self._installed = installed
        self._rules = rules

    async def can(self, principal: Principal, action: Action, resource: Resource) -> bool:
        return can(
            principal,
            action,
            resource,
            await self._project_access(
                principal, resource, with_rules=action in RULED_ACTIONS | GROUP_RULED_ACTIONS
            ),
            await self._member_permissions(resource),
        )

    async def member_count(self, project_id: ProjectId) -> int:
        """The four-eyes count as it was: own members and people a group role reaches, the
        installation's account left out (ST-2)."""
        members = {
            membership.user_id
            for membership in await self._memberships.list_for_project(project_id)
        }
        members |= await self._groups.people_with_roles(project_id)
        installation = await self._users.find_installation()
        if installation is not None:
            members.discard(installation.id)
        return len(members)

    async def _member_permissions(self, resource: Resource) -> MemberPermissions | None:
        """The installation's member permissions, read only for installation questions."""
        if not isinstance(resource, InstallationResource):
            return None
        return (await self._installed.current()).member_permissions()

    async def _project_access(
        self, principal: Principal, resource: Resource, *, with_rules: bool
    ) -> ProjectAccess | None:
        """`with_rules` reads the project's rules too, for an action they govern."""
        project_id = project_id_of(resource)
        if project_id is None:
            return None
        # A project without a record answers as before: the use case says it doesn't exist.
        project = await self._projects.find_by_id(project_id)
        membership = await self._memberships.find(project_id, principal.user_id)
        role = strongest_role(
            [
                membership.role if membership is not None else None,
                *await self._groups.roles_in(project_id, principal.user_id),
            ]
        )
        # Curation scopes matter only for items; project questions skip those lookups.
        scopes = (
            await self._curation_scopes(project_id, principal.user_id)
            if isinstance(resource, ItemResource)
            else frozenset[CurationScope]()
        )
        rules = (
            await self._rules.of(project_id)
            if with_rules and role is not None and isinstance(resource, ProjectResource)
            else None
        )
        return ProjectAccess(
            project_id=project_id,
            user_id=principal.user_id,
            role=role,
            curation_scopes=scopes,
            rule_roles=rules.rule_roles() if rules is not None else None,
            group_ids=await self._groups.group_ids_of(principal.user_id)
            if rules is not None
            else frozenset(),
            rule_groups=rules.rule_groups((await self._installed.current()).server_key_groups)
            if rules is not None
            else None,
            release_only=await self._release_only(principal, project),
            project_state=ProjectState.ACTIVE if project is None else project.state,
            deletable=project is None or project.deletable,
        )

    async def _curation_scopes(
        self, project_id: ProjectId, user_id: UserId
    ) -> frozenset[CurationScope]:
        """The person's own curation scopes and the kind-wide ones of their groups (F133)."""
        assignments = await self._curator_assignments.list_for(project_id, user_id=user_id)
        curations = await self._groups.curations_reaching(project_id, user_id)
        return frozenset(
            (
                *(assignment.scope for assignment in assignments),
                *(
                    CurationScope(item_kind=kind, item_id=None)
                    for curation in curations
                    for kind in curation.kinds
                ),
            )
        )

    async def _release_only(self, principal: Principal, project: Project | None) -> bool:
        """Whether the project is the installation's core and the principal a person. The
        installation's account never changes once it exists, so it is read until then only."""
        if project is None or not project.installation_owned:
            return False
        if self._installation is None:
            installation = await self._users.find_installation()
            if installation is None:
                return False
            self._installation = installation.id
        return principal.user_id != self._installation
