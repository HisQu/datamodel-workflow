"""Project members and their roles. Every project keeps a project administrator.

Who may manage members adds an account they find through `suggest` (F15); the
installation's other accounts stay hidden from everyone else.

The last-administrator check reads, then writes. Two project administrators demoting each
other at the same moment can both pass it; an account administrator, who manages every
project, then appoints a new one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import with_inner_groups
from dmw.accounts.domain.member_suggestions import (
    MAXIMUM_SUGGESTIONS,
    AccountSuggestion,
    SuggestionQuery,
    email_hint,
)
from dmw.accounts.domain.permissions import Action, Principal, ProjectResource
from dmw.accounts.domain.project_access import PersonAccess, project_holdings
from dmw.accounts.domain.projects import (
    Membership,
    ProjectMember,
    ProjectRole,
    is_last_project_administrator,
)
from dmw.accounts.domain.users import AccountKind
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    existing_project,
    not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.domain.users import User
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.request_throttle import ClientAddress, RequestThrottle
    from dmw.kernel.ids import ProjectId, UserId


@final
class MemberService:
    __slots__ = ("_access", "_clock", "_history", "_storage", "_suggestion_throttle")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
        suggestion_throttle: RequestThrottle,
    ) -> None:
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history
        self._suggestion_throttle = suggestion_throttle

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
        project_administrators = sum(
            membership.role is ProjectRole.PROJECT_ADMINISTRATOR for membership in memberships
        )
        return [
            _member(users[membership.user_id], membership.role, project_administrators)
            for membership in memberships
        ]

    async def people_with_access(
        self, principal: Principal, project_id: ProjectId
    ) -> list[PersonAccess]:
        """Everyone with a role in the project, by their own membership or a group's, where
        each role and curation comes from, and what each may do there now (F133), by name.
        Needs `read_project`."""
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        storage = self._storage
        grants = await storage.group_grants.list_for_project(project_id)
        curations = await storage.group_curations.list_for_project(project_id)
        groups = {
            group.id: group
            for group in (
                *await storage.groups.list_installation_groups(),
                *await storage.groups.list_project_groups(project_id),
            )
        }
        giving = [grant.group_id for grant in grants] + [cur.group_id for cur in curations]
        holdings = project_holdings(
            memberships=await storage.memberships.list_for_project(project_id),
            grants=grants,
            curations=curations,
            groups=groups,
            group_members=await storage.group_members.list_for(with_inner_groups(giving, groups)),
            assignments=await storage.curator_assignments.list_for(project_id),
        )
        users = await storage.users.find_by_ids(holding.user_id for holding in holdings)
        people = [
            PersonAccess(
                user=user,
                holding=holding,
                actions=await self._access.permitted_actions(
                    Principal(user_id=user.id, account_role=user.account_role),
                    ProjectResource(project_id),
                ),
            )
            for holding in holdings
            if (user := users.get(holding.user_id)) is not None
        ]
        return sorted(people, key=lambda person: str(person.user.display_name).casefold())

    async def suggest(
        self, principal: Principal, project_id: ProjectId, typed: str, address: ClientAddress
    ) -> list[AccountSuggestion]:
        """Accounts that are not members yet and match what was typed, for adding (F15).
        Nothing for a query shorter than a few characters; `RATE_LIMITED` past the limit."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        query = SuggestionQuery.parse(typed)
        if query is None:
            return []
        self._suggestion_throttle.admit(principal.user_id, address)
        memberships = await self._storage.memberships.list_for_project(project_id)
        users = await self._storage.users.find_suggestions(
            query,
            excluding=(membership.user_id for membership in memberships),
            limit=MAXIMUM_SUGGESTIONS,
        )
        return [
            AccountSuggestion(
                user_id=user.id, display_name=user.display_name, email_hint=email_hint(user.email)
            )
            for user in users
        ]

    async def add(
        self, principal: Principal, project_id: ProjectId, *, user_id: UserId, role: ProjectRole
    ) -> ProjectMember:
        """Add an existing account, found through `suggest`. People without one are invited
        instead."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        user = await self._storage.users.find_joinable(user_id)
        if user is None:
            raise not_found(
                ResourceKindName.ACCOUNT, "No active account has this ID. Invite them instead."
            )
        membership = Membership(
            project_id=project_id,
            user_id=user.id,
            role=role,
            added_by=principal.user_id,
            added_at=self._clock.now(),
        )
        if not await self._storage.memberships.insert(membership):
            raise already_exists(
                ResourceKindName.MEMBERSHIP, "This account is a member of the project already."
            )
        await self._history.membership_granted(project_id, user.id, role, actor=principal.user_id)
        return _member(user, role, await self._count_project_administrators(project_id))

    async def change_role(
        self, principal: Principal, project_id: ProjectId, user_id: UserId, role: ProjectRole
    ) -> ProjectMember:
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        membership = await self._existing_membership(project_id, user_id)
        await self._keep_the_installation(user_id)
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
        return _member(user, changed.role, await self._count_project_administrators(project_id))

    async def remove(self, principal: Principal, project_id: ProjectId, user_id: UserId) -> None:
        """Remove a member and their curator assignments in the project."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        membership = await self._existing_membership(project_id, user_id)
        await self._keep_the_installation(user_id)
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

    async def _keep_the_installation(self, user_id: UserId) -> None:
        """Raise if `user_id` is the installation's account: it administers its own project,
        the DMW project, and loads its library there (ADR-0037 D5)."""
        user = await self._storage.users.find_by_id(user_id)
        if user is not None and user.kind is AccountKind.INSTALLATION:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "The installation's own account keeps its place in the project.",
                details={"action": Action.MANAGE_MEMBERS.value, "reason": "installation"},
            )

    async def _keep_a_project_administrator(self, leaving: Membership) -> None:
        """Raise if `leaving` is the project's only project administrator."""
        if leaving.role is not ProjectRole.PROJECT_ADMINISTRATOR:
            return
        count = await self._count_project_administrators(leaving.project_id)
        if is_last_project_administrator(leaving.role, count):
            raise DmwError(
                ErrorCode.LAST_PROJECT_ADMINISTRATOR,
                "A project needs a project administrator. Appoint another one first.",
                details={"project_id": str(leaving.project_id)},
            )

    async def _count_project_administrators(self, project_id: ProjectId) -> int:
        return await self._storage.memberships.count_with_role(
            project_id, ProjectRole.PROJECT_ADMINISTRATOR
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


def _member(user: User, role: ProjectRole, project_administrators: int) -> ProjectMember:
    return ProjectMember(
        user=user,
        role=role,
        last_project_administrator=is_last_project_administrator(role, project_administrators),
    )
