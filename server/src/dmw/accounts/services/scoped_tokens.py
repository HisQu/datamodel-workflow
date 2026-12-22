"""Issuing and checking the MCP endpoint's scoped tokens (ADR-0009, mcp-endpoint.md).

Module C asks for a token per agent session, scoped to that session of one Thread, and
revokes them when the session ends, the Thread is saved or closed, or the host changes.
A token works only while it is active, unexpired, its user enabled and its project not
deleted (F121); anything else is `authentication_required` without a reason, like a session.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.identifiers import ScopedTokenId
from dmw.accounts.domain.permissions import Principal
from dmw.accounts.domain.project_lifecycle import REMOVED_PROJECT_STATES
from dmw.accounts.domain.scoped_tokens import ScopedToken, ScopedTokenState
from dmw.accounts.domain.users import AccountState
from dmw.accounts.services.shared_lookups import existing_user
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from dmw.accounts.domain.scoped_tokens import TokenScope, TokenScopeFilter
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class IssuedScopedToken:
    """A new token; its value is handed to the connector once and never stored."""

    token: SecretToken
    record: ScopedToken


@dataclass(frozen=True, slots=True, kw_only=True)
class ScopedTokenGrant:
    """What a presented token allows: act as `principal` in `project_id` for `scope`."""

    token_id: ScopedTokenId
    principal: Principal
    project_id: ProjectId
    scope: TokenScope
    expires_at: datetime


def _authentication_required() -> DmwError:
    return DmwError(ErrorCode.AUTHENTICATION_REQUIRED, "The token is missing or no longer valid.")


@final
class ScopedTokenService:
    __slots__ = ("_clock", "_storage")

    def __init__(self, *, storage: AccountRecords, clock: Clock) -> None:
        self._storage = storage
        self._clock = clock

    async def issue(
        self, *, user_id: UserId, project_id: ProjectId, scope: TokenScope, lifetime: timedelta
    ) -> IssuedScopedToken:
        if lifetime.total_seconds() <= 0:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A scoped token needs a positive lifetime.",
                details={"field": "lifetime", "rule": "positive"},
            )
        user = await existing_user(self._storage.users, user_id)
        if user.state is not AccountState.ACTIVE:
            raise DmwError(ErrorCode.ACCOUNT_DISABLED, "The account is disabled.")
        now = self._clock.now()
        token = SecretToken.issue(TokenPurpose.MCP)
        record = ScopedToken(
            id=ScopedTokenId.generate(),
            user_id=user_id,
            project_id=project_id,
            scope=scope,
            stored_state=ScopedTokenState.ACTIVE,
            issued_at=now,
            expires_at=now + lifetime,
            revoked_at=None,
        )
        await self._storage.scoped_tokens.insert(record, token.digest())
        return IssuedScopedToken(token=token, record=record)

    async def authenticate(self, token: SecretToken) -> ScopedTokenGrant:
        if not token.has_purpose(TokenPurpose.MCP):
            raise _authentication_required()
        record = await self._storage.scoped_tokens.find_by_digest(token.digest())
        if (
            record is None
            or record.observed_state(self._clock.now()) is not ScopedTokenState.ACTIVE
        ):
            raise _authentication_required()
        user = await self._storage.users.find_by_id(record.user_id)
        if user is None or user.state is not AccountState.ACTIVE:
            raise _authentication_required()
        project = await self._storage.projects.find_by_id(record.project_id)
        if project is not None and project.state in REMOVED_PROJECT_STATES:
            raise _authentication_required()
        return ScopedTokenGrant(
            token_id=record.id,
            principal=Principal(user_id=user.id, account_role=user.account_role),
            project_id=record.project_id,
            scope=record.scope,
            expires_at=record.expires_at,
        )

    async def revoke(self, scope_filter: TokenScopeFilter) -> int:
        """Revoke every active token whose scope matches; return how many."""
        return await self._storage.scoped_tokens.revoke_matching(
            scope_filter, now=self._clock.now()
        )

    async def revoke_one(self, token_id: ScopedTokenId) -> bool:
        """Revoke one token, as when the session it was issued in ended meanwhile."""
        return await self._storage.scoped_tokens.revoke(token_id, now=self._clock.now())

    async def revoke_all_of(self, user_id: UserId) -> int:
        """Revoke every active token of the user, whatever its scope: Git, agent session or
        upload (`CredentialEnds`); return how many."""
        return await self._storage.scoped_tokens.revoke_all_of_user(user_id, now=self._clock.now())
