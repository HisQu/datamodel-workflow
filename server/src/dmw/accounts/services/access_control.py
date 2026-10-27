"""`AccessControl`: looks up a principal's project access (their own membership and the
roles their groups hold, F18), the project's rules where an action depends on them (F17),
and the installation's member permissions (ST-1), and asks the pure `can`."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import strongest_role
from dmw.accounts.domain.permissions import (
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
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.domain.identifiers import CuratorAssignmentId
    from dmw.accounts.domain.permissions import Principal, Resource
    from dmw.accounts.persistence.curators import CuratorAssignmentRepository
    from dmw.accounts.persistence.projects import MembershipRepository
    from dmw.accounts.services.group_access import GroupAccess
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.rules_in_force import RulesInForce


@final
class AccessControl:
    __slots__ = ("_curator_assignments", "_groups", "_installed", "_memberships", "_rules")

    def __init__(
        self,
        memberships: MembershipRepository,
        curator_assignments: CuratorAssignmentRepository,
        installed: InstalledSettings,
        rules: RulesInForce,
        groups: GroupAccess,
    ) -> None:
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
                principal, resource, with_rules=action is Action.MAKE_RELEASE
            ),
            await self._member_permissions(resource),
        )

    async def require(self, principal: Principal, action: Action, resource: Resource) -> None:
        """Return if permitted; otherwise raise `PERMISSION_DENIED`."""
        if not await self.can(principal, action, resource):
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

    async def covering_assignments(
        self, principal: Principal, item: ItemResource
    ) -> tuple[CuratorAssignmentId, ...]:
        """The principal's curator assignments that let them review `item` now; empty if
        they may not. A review decision stores these, so it keeps saying what its reviewer
        held when deciding after an assignment is removed (Q-67)."""
        if not await self.can(principal, Action.REVIEW_CHANGE, item):
            return ()
        assignments = await self._curator_assignments.list_for(
            item.project_id, user_id=principal.user_id
        )
        return tuple(
            assignment.id
            for assignment in assignments
            if assignment.scope.covers(item.item_kind, item.item_id)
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
        membership = await self._memberships.find(project_id, principal.user_id)
        role = strongest_role(
            [
                membership.role if membership is not None else None,
                *await self._groups.roles_in(project_id, principal.user_id),
            ]
        )
        # Curation scopes matter only for items; project questions skip that lookup.
        assignments = (
            await self._curator_assignments.list_for(project_id, user_id=principal.user_id)
            if isinstance(resource, ItemResource)
            else []
        )
        return ProjectAccess(
            project_id=project_id,
            user_id=principal.user_id,
            role=role,
            curation_scopes=frozenset(assignment.scope for assignment in assignments),
            release_roles=(await self._rules.of(project_id)).release_roles
            if with_rules and role is not None and isinstance(resource, ProjectResource)
            else None,
        )
