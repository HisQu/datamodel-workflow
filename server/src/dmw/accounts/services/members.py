"""Project members and their roles. Every project keeps a project administrator.

The last-administrator check reads, then writes. Two project administrators demoting each
other at the same moment can both pass it; an account administrator, who manages every
project, then appoints a new one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.projects import Membership, ProjectMember, ProjectRole
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    existing_project,
    not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import InsertOutcome

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.values import EmailAddress
    from dmw.accounts.persistence.storage import AccountsStorage
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.ids import ProjectId, UserId


@final
class MemberService:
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

    async def list_members(
        self, principal: Principal, project_id: ProjectId
    ) -> list[ProjectMember]:
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        memberships = await self._storage.memberships.list_for_project(project_id)
        users = await self._storage.users.find_by_ids(
            membership.user_id for membership in memberships
        )
        missing = [str(m.user_id) for m in memberships if m.user_id not in users]
        if missing:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A membership refers to an account that does not exist.",
                details={"project_id": str(project_id), "user_ids": list(missing)},
            )
        return [
            ProjectMember(user=users[membership.user_id], role=membership.role)
            for membership in memberships
        ]

    async def add(
        self, principal: Principal, project_id: ProjectId, *, email: EmailAddress, role: ProjectRole
    ) -> ProjectMember:
        """Add an existing account. People without one are invited instead."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        user = await self._storage.users.find_by_email(email)
        if user is None:
            raise not_found(
                ResourceKindName.ACCOUNT, "No account has this email. Invite it instead."
            )
        membership = Membership(
            project_id=project_id,
            user_id=user.id,
            role=role,
            added_by=principal.user_id,
            added_at=self._clock.now(),
        )
        if await self._storage.memberships.insert(membership) is InsertOutcome.DUPLICATE_KEY:
            raise already_exists(
                ResourceKindName.MEMBERSHIP, "This account is a member of the project already."
            )
        await self._history.membership_granted(project_id, user.id, role, actor=principal.user_id)
        return ProjectMember(user=user, role=role)

    async def change_role(
        self, principal: Principal, project_id: ProjectId, user_id: UserId, role: ProjectRole
    ) -> ProjectMember:
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        membership = await self._existing_membership(project_id, user_id)
        if role is not ProjectRole.PROJECT_ADMINISTRATOR:
            await self._keep_a_project_administrator(membership)
        changed = await self._storage.memberships.change_role(project_id, user_id, role)
        user = await self._storage.users.find_by_id(user_id)
        if changed is None or user is None:
            raise self._membership_not_found()
        if membership.role is not role:
            await self._history.project_role_changed(
                project_id, user_id, role, actor=principal.user_id
            )
        return ProjectMember(user=user, role=changed.role)

    async def remove(self, principal: Principal, project_id: ProjectId, user_id: UserId) -> None:
        """Remove a member and their curator assignments in the project."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        membership = await self._existing_membership(project_id, user_id)
        await self._keep_a_project_administrator(membership)
        if not await self._storage.memberships.delete(project_id, user_id):
            raise self._membership_not_found()
        # A stale assignment would grant nothing (reviewing needs a membership), but it
        # must not come back to life if the user rejoins.
        assignments = await self._storage.curator_assignments.list_for(project_id, user_id=user_id)
        await self._storage.curator_assignments.delete_all_of(project_id, user_id)
        for assignment in assignments:
            await self._history.curation_revoked(assignment, actor=principal.user_id)
        await self._history.membership_revoked(project_id, user_id, actor=principal.user_id)

    async def _keep_a_project_administrator(self, leaving: Membership) -> None:
        """Raise if `leaving` is the project's only project administrator."""
        if leaving.role is not ProjectRole.PROJECT_ADMINISTRATOR:
            return
        count = await self._storage.memberships.count_with_role(
            leaving.project_id, ProjectRole.PROJECT_ADMINISTRATOR
        )
        if count <= 1:
            raise DmwError(
                ErrorCode.LAST_PROJECT_ADMINISTRATOR,
                "A project needs a project administrator. Appoint another one first.",
                details={"project_id": str(leaving.project_id)},
            )

    async def _existing_membership(self, project_id: ProjectId, user_id: UserId) -> Membership:
        membership = await self._storage.memberships.find(project_id, user_id)
        if membership is None:
            raise self._membership_not_found()
        return membership

    @staticmethod
    def _membership_not_found() -> DmwError:
        return not_found(
            ResourceKindName.MEMBERSHIP, "This account is not a member of the project."
        )
