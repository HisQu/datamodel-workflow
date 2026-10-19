"""`AccessControl`: looks up a principal's project access and asks the pure `can`."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permissions import (
    ItemResource,
    ProjectAccess,
    can,
    permitted_actions,
    project_id_of,
    resource_kind_of,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Action, Principal, Resource
    from dmw.accounts.persistence.curators import CuratorAssignmentRepository
    from dmw.accounts.persistence.projects import MembershipRepository


@final
class AccessControl:
    __slots__ = ("_curator_assignments", "_memberships")

    def __init__(
        self,
        memberships: MembershipRepository,
        curator_assignments: CuratorAssignmentRepository,
    ) -> None:
        self._memberships = memberships
        self._curator_assignments = curator_assignments

    async def can(self, principal: Principal, action: Action, resource: Resource) -> bool:
        return can(principal, action, resource, await self._project_access(principal, resource))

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
            principal, resource, await self._project_access(principal, resource)
        )

    async def _project_access(
        self, principal: Principal, resource: Resource
    ) -> ProjectAccess | None:
        project_id = project_id_of(resource)
        if project_id is None:
            return None
        membership = await self._memberships.find(project_id, principal.user_id)
        # Curation scopes matter only for items; project questions skip that lookup.
        assignments = (
            await self._curator_assignments.list_for(project_id, user_id=principal.user_id)
            if isinstance(resource, ItemResource)
            else []
        )
        return ProjectAccess(
            project_id=project_id,
            user_id=principal.user_id,
            role=membership.role if membership is not None else None,
            curation_scopes=frozenset(assignment.scope for assignment in assignments),
        )
