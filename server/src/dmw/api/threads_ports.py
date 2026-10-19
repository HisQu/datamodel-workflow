"""Module A behind module C's ports (threads `ports.py`). The composition root is the one
place that knows both modules, so C never imports A (architecture §4.3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.accounts import SecretToken, TokenScope, TokenScopeFilter
from dmw.threads import AuthenticatedConnectorIdentity, IssuedSessionToken

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from datetime import timedelta

    from dmw.accounts import AccountsModule, ScopedTokenGrant
    from dmw.kernel.ids import AgentSessionKey, ConnectorId, ProjectId, ThreadId, UserId

THREAD_AGENT_SESSION_SCOPE: Final = "thread_agent_session"
"""The scope kind of MCP tokens (mcp-endpoint.md, Tokens); module A stores it unread."""


@final
class AccountsConnectorIdentity:
    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    def issue_challenge(self) -> tuple[str, str]:
        challenge = self._accounts.connector_authentication.issue_challenge()
        return challenge.nonce, challenge.server_origin

    async def authenticate(
        self, *, nonce: str, connector_id: ConnectorId, signature: str
    ) -> AuthenticatedConnectorIdentity:
        await self._accounts.ensure_storage_ready()
        authenticated = await self._accounts.connector_authentication.authenticate(
            nonce=nonce, connector_id=connector_id, signature=signature
        )
        return AuthenticatedConnectorIdentity(
            connector_id=authenticated.connector.id, user_id=authenticated.principal.user_id
        )

    async def is_active(self, connector_id: ConnectorId) -> bool:
        return (
            await self._accounts.connector_authentication.active_connector(connector_id) is not None
        )


@final
class AccountsSessionTokens:
    __slots__ = ("_accounts", "_lifetime")

    def __init__(self, accounts: AccountsModule, *, lifetime: timedelta) -> None:
        self._accounts = accounts
        self._lifetime = lifetime

    async def issue(
        self,
        *,
        host: UserId,
        project_id: ProjectId,
        thread_id: ThreadId,
        session_key: AgentSessionKey,
        connector_id: ConnectorId,
    ) -> IssuedSessionToken:
        issued = await self._accounts.scoped_tokens.issue(
            user_id=host,
            project_id=project_id,
            scope=TokenScope(
                kind=THREAD_AGENT_SESSION_SCOPE,
                attributes={
                    "thread_id": str(thread_id),
                    "session_key": str(session_key),
                    "connector_id": str(connector_id),
                },
            ),
            lifetime=self._lifetime,
        )
        return IssuedSessionToken(token=issued.token.value, expires_at=issued.record.expires_at)

    async def revoke_session(self, session_key: AgentSessionKey) -> None:
        await self._revoke({"session_key": str(session_key)})

    async def revoke_thread(self, thread_id: ThreadId) -> None:
        await self._revoke({"thread_id": str(thread_id)})

    async def revoke_connector(self, connector_id: ConnectorId) -> None:
        await self._revoke({"connector_id": str(connector_id)})

    async def authenticate(self, token: str) -> ScopedTokenGrant:
        """For the MCP endpoint: the grant of a presented token, if it is one of these."""
        return await self._accounts.scoped_tokens.authenticate(SecretToken(token))

    async def _revoke(self, attributes: dict[str, str]) -> None:
        await self._accounts.scoped_tokens.revoke(
            TokenScopeFilter(kind=THREAD_AGENT_SESSION_SCOPE, attributes=attributes)
        )


@final
class AccountsParticipantDirectory:
    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def display_names(self, user_ids: Collection[UserId]) -> Mapping[str, str]:
        names = await self._accounts.users.display_names(user_ids)
        return {str(user_id): name for user_id, name in names.items()}
