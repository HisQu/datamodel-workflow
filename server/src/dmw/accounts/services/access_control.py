"""`AccessControl`: looks up a principal's project access (their own membership and the
roles their groups hold, F18), the project's rules and the principal's groups where an
action depends on them (F17, ADR-0031 D5, MA-C4),
the installation's member permissions (ST-1), whether the project is the installation's
core, which people only read (ADR-0037 D5), and whether it is deleted (F121), and asks the
pure `can`."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import GroupCurationReference, strongest_role
from dmw.accounts.domain.permissions import (
    GROUP_RULED_ACTIONS,
    RULED_ACTIONS,
    Action,
    InstallationResource,
    ItemResource,
    MemberPermissions,
    ProjectAccess,
    ProjectResource,
    can,
    permitted_actions,
    project_id_of,
    resource_kind_of,
)
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.domain.projects import CurationScope
from dmw.accounts.services.shared_lookups import ResourceKindName, not_found
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.domain.groups import CoveringGrant
    from dmw.accounts.domain.permissions import Principal, Resource
    from dmw.accounts.domain.projects import Project
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.persistence.ports.projects import (
        CuratorAssignmentRecords,
        MembershipRecords,
        ProjectRecords,
    )
    from dmw.accounts.services.group_access import GroupAccess
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.rules_in_force import RulesInForce
    from dmw.kernel.ids import ProjectId, UserId


@final
class AccessControl:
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

    async def require(self, principal: Principal, action: Action, resource: Resource) -> None:
        """Return if permitted; otherwise raise `PERMISSION_DENIED`, or `RESOURCE_NOT_FOUND`
        for a deleted project, which is gone for everyone (F121)."""
        project_access = await self._project_access(
            principal, resource, with_rules=action in RULED_ACTIONS | GROUP_RULED_ACTIONS
        )
        if project_access is not None and project_access.project_state is not ProjectState.ACTIVE:
            raise not_found(ResourceKindName.PROJECT, "This project was deleted.")
        if not can(
            principal, action, resource, project_access, await self._member_permissions(resource)
        ):
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                f"You may not {action.value.replace('_', ' ')} here.",
                details={
                    "action": action.value,
                    "resource_kind": resource_kind_of(resource).value,
                },
            )

    async def permitted_actions(
        self, principal: Principal, resource: Resource
    ) -> frozenset[Action]:
        return permitted_actions(
            principal,
            resource,
            await self._project_access(principal, resource, with_rules=True),
            await self._member_permissions(resource),
        )

    async def covering_grants(
        self, principal: Principal, item: ItemResource
    ) -> tuple[CoveringGrant, ...]:
        """What lets the principal review `item` now: their curator assignments and their
        groups' curation (F133); empty if they may not. A review decision stores these, so it
        keeps saying what its reviewer held when deciding after a grant is taken (Q-67)."""
        if not await self.can(principal, Action.REVIEW_CHANGE, item):
            return ()
        assignments = await self._curator_assignments.list_for(
            item.project_id, user_id=principal.user_id
        )
        curations = await self._groups.curations_reaching(item.project_id, principal.user_id)
        return (
            *(
                assignment.id
                for assignment in assignments
                if assignment.scope.covers(item.item_kind, item.item_id)
            ),
            *(
                GroupCurationReference(group_id=curation.group_id, item_kind=item.item_kind)
                for curation in curations
                if item.item_kind in curation.kinds
            ),
        )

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
