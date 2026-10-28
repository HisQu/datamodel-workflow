"""`ServerKeyUsers`: who may run agent turns on the server's paid API keys (MA-C4; Johannes,
2026-10-28: "only users that were added in the project settings to a group of people who are
allowed to use paid server tokens with the servers API keys can use the Server"). Built
provisionally, awaiting acceptance of ADR-0023.

In a project, an active member who is in a group its rule `server_key_groups` names and
account administrators approved (Q-SK-1), as the pure `can` decides
(`Action.USE_SERVER_KEYS`). Everyone else runs on their own PC's
connector. Server keys (module C) ask this through their port, per turn and for the list
of people who get a server host.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permissions import Action, Principal, ProjectResource
from dmw.accounts.domain.users import AccountState

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.persistence.ports.projects import ProjectRecords
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.group_access import GroupAccess
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.rules_in_force import RulesInForce
    from dmw.kernel.ids import ProjectId, UserId


@final
class ServerKeyUsers:
    __slots__ = ("_access", "_group_access", "_installed", "_projects", "_rules", "_users")

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        users: UserRecords,
        projects: ProjectRecords,
        access: AccessControl,
        rules: RulesInForce,
        installed: InstalledSettings,
        group_access: GroupAccess,
    ) -> None:
        self._installed = installed
        self._users = users
        self._projects = projects
        self._access = access
        self._rules = rules
        self._group_access = group_access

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
        approved = (await self._installed.current()).server_key_groups
        for project in await self._projects.list_by_ids(None):
            groups = (await self._rules.of(project.id)).server_key_groups & approved
            for user_id in await self._group_access.people_in(project.id, groups) - found:
                if await self.may_use(user_id, project.id):
                    found.add(user_id)
        return frozenset(found)
