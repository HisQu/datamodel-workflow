"""Ports module C needs from outside, filled in at composition (threads.md, Required
interfaces). Module C never imports module A; the composition root adapts A to these."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime  # noqa: TC003 - used in a runtime dataclass annotation
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from dmw.kernel.ids import AgentSessionKey, ConnectorId, ProjectId, ThreadId, UserId


class ParticipantDirectory(Protocol):
    """Display names of users, for the pending-messages block and preambles (T-6)."""

    async def display_names(self, user_ids: Collection[UserId]) -> Mapping[str, str]:
        """User ID text → display name, for the users that exist."""
        ...


@dataclass(frozen=True, slots=True)
class AuthenticatedConnectorIdentity:
    connector_id: ConnectorId
    user_id: UserId


@dataclass(frozen=True, slots=True)
class IssuedSessionToken:
    token: str
    """Sent to the connector once in `turn.start`; never stored or logged."""
    expires_at: datetime


class ConnectorIdentity(Protocol):
    """Module A's connector devices (ADR-0009): challenges, signatures, revocation."""

    def issue_challenge(self) -> tuple[str, str]:
        """A fresh nonce and the server origin it is for."""
        ...

    async def authenticate(
        self, *, nonce: str, connector_id: ConnectorId, signature: str
    ) -> AuthenticatedConnectorIdentity:
        """`authentication_required` or `connector_revoked` if not a valid device."""
        ...

    async def is_active(self, connector_id: ConnectorId) -> bool:
        """The device is active and its user enabled."""
        ...


class SessionTokens(Protocol):
    """Module A's scoped tokens for the MCP endpoint (mcp-endpoint.md, Tokens)."""

    async def issue(
        self,
        *,
        host: UserId,
        project_id: ProjectId,
        thread_id: ThreadId,
        session_key: AgentSessionKey,
        connector_id: ConnectorId,
    ) -> IssuedSessionToken: ...

    async def revoke_session(self, session_key: AgentSessionKey) -> None: ...

    async def revoke_thread(self, thread_id: ThreadId) -> None: ...

    async def revoke_connector(self, connector_id: ConnectorId) -> None: ...
