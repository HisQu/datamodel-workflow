"""`ServerKeyUsers`: who may run agent turns on the server's paid API keys (MA-C4; Johannes,
2026-10-28: "only users that were added in the project settings to a group of people who are
allowed to use paid server tokens with the servers API keys can use the Server"). Built
provisionally, awaiting acceptance of ADR-0023.

In a project, an active person one of whose groups allows "Run agents on the server's API keys"
there, as the permission check decides (`Action.USE_SERVER_KEYS`; permissions revision 3).
Only holders of "Manage server keys and budgets" switch that on for a group (GS-4). Everyone
else runs on their own PC's connector. Server keys (module C) ask this through their port, per
turn and for the list of people who get a server host.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permission_sets import Grant, Permission
from dmw.accounts.domain.permissions import Action, Principal, ProjectResource
from dmw.accounts.domain.users import AccountState

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.persistence.ports.projects import ProjectRecords
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.ids import ProjectId, UserId


@final
class ServerKeyUsers:
    __slots__ = ("_access", "_projects", "_reader", "_users")

    def __init__(
        self,
        *,
        users: UserRecords,
        projects: ProjectRecords,
        access: AccessControl,
        reader: PermissionReader,
    ) -> None:
        self._users = users
        self._projects = projects
        self._access = access
        self._reader = reader

    async def may_use(self, user_id: UserId, project_id: ProjectId) -> bool:
        """Whether the person's agent turns in the project may run on the server's keys."""
        user = await self._users.find_by_id(user_id)
        if user is None or user.state is not AccountState.ACTIVE:
            return False
        principal = Principal(user_id=user.id, account_role=user.account_role)
        return await self._access.can(
            principal, Action.USE_SERVER_KEYS, ProjectResource(project_id)
        )

    async def everyone(self) -> frozenset[UserId]:
        """Everyone who may use the keys in at least one project: who gets a server host."""
        found: set[UserId] = set()
        keys = Grant(Permission.SERVER_KEYS)
        for project in await self._projects.list_by_ids(None):
            for user_id in await self._reader.holders_in(project.id, keys) - found:
                if await self.may_use(user_id, project.id):
                    found.add(user_id)
        return frozenset(found)
