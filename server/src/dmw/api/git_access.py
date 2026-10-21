"""Module A behind DMW's Git host: the tokens a Git client presents, and who may push.

Git tokens are scoped tokens (kind `git_access`) bound to one user and one project. A
person gets one from the web app; a connector gets one for its workspace (M3-11). Module
B's host never sees accounts; this adapter is the one place that knows both (architecture
§4.3). Built provisionally, awaiting acceptance (ADR-0022).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.accounts import Action, ProjectResource, SecretToken, TokenScope, TokenScopeFilter
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from dmw.accounts import AccountsModule, Principal, ScopedTokenGrant
    from dmw.kernel.ids import ConnectorId, ProjectId, UserId

GIT_ACCESS_SCOPE: Final = "git_access"


@dataclass(frozen=True, slots=True)
class IssuedGitToken:
    token: str
    expires_at: datetime


@final
class AccountsGitAccess:
    __slots__ = ("_accounts", "_lifetime")

    def __init__(self, accounts: AccountsModule, *, lifetime: timedelta) -> None:
        self._accounts = accounts
        self._lifetime = lifetime

    async def issue(
        self,
        principal: Principal,
        project_id: ProjectId,
        *,
        label: str,
        connector_id: ConnectorId | None,
    ) -> IssuedGitToken:
        """A token for the principal in the project; they need `read_repository` there."""
        await self._accounts.access.require(
            principal, Action.READ_REPOSITORY, ProjectResource(project_id)
        )
        attributes = {"label": label[:100] or "git"}
        if connector_id is not None:
            attributes["connector_id"] = str(connector_id)
        issued = await self._accounts.scoped_tokens.issue(
            user_id=principal.user_id,
            project_id=project_id,
            scope=TokenScope(kind=GIT_ACCESS_SCOPE, attributes=attributes),
            lifetime=self._lifetime,
        )
        return IssuedGitToken(token=issued.token.value, expires_at=issued.record.expires_at)

    async def issue_for_connector(
        self, user_id: UserId, project_id: ProjectId, connector_id: ConnectorId
    ) -> IssuedGitToken | None:
        """A fresh token for one connector and project, replacing the one it had; `None` if
        the user is gone, disabled or may no longer read the project."""
        principal = await self._accounts.users.active_principal(user_id)
        if principal is None or not await self.can(principal, Action.READ_REPOSITORY, project_id):
            return None
        await self._accounts.scoped_tokens.revoke(
            TokenScopeFilter(
                kind=GIT_ACCESS_SCOPE,
                attributes={"connector_id": str(connector_id), "project": str(project_id)},
            )
        )
        issued = await self._accounts.scoped_tokens.issue(
            user_id=user_id,
            project_id=project_id,
            scope=TokenScope(
                kind=GIT_ACCESS_SCOPE,
                attributes={
                    "label": "connector",
                    "connector_id": str(connector_id),
                    "project": str(project_id),
                },
            ),
            lifetime=self._lifetime,
        )
        return IssuedGitToken(token=issued.token.value, expires_at=issued.record.expires_at)

    async def authenticate(self, token: str) -> ScopedTokenGrant | None:
        """The grant of a Git token; `None` for anything else, with no reason given."""
        try:
            await self._accounts.ensure_storage_ready()
            grant = await self._accounts.scoped_tokens.authenticate(SecretToken(token))
        except DmwError:
            return None
        return grant if grant.scope.kind == GIT_ACCESS_SCOPE else None

    async def can(self, principal: Principal, action: Action, project_id: ProjectId) -> bool:
        return await self._accounts.access.can(principal, action, ProjectResource(project_id))

    async def is_source_maintainer(self, principal: Principal, project_id: ProjectId) -> bool:
        """A project administrator or a curator of the project (provisional, Q-122)."""
        if await self.can(principal, Action.MANAGE_CURATORS, project_id):
            return True
        curators = await self._accounts.curators.kind_curators(project_id)
        return any(principal.user_id in users for users in curators.values())
