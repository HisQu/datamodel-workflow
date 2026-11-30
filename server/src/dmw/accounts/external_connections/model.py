"""Values of external connections: who owns a connection, its states, a binding of one
repository to one project's source, and what a provider hands back (ADR-0035).

Credentials are `SecretStr`, so a value printed or logged by mistake shows no token.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import TypedIdentifier
from dmw.kernel.remote_addresses import github_repository_key
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from pydantic import SecretStr

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.secret_vault import SealedSecret


@final
class ExternalConnectionId(TypedIdentifier):
    """One person's connection to one provider."""

    __slots__ = ()


@final
class RepositoryBindingId(TypedIdentifier):
    """One project's source reading one upstream repository through one connection."""

    __slots__ = ()


class ConnectionOwnerKind(StrEnum):
    PERSON = "person"
    PROJECT = "project"
    """Not built: a project's continuing grant awaits Johannes's decision (ADR-0035 D3)."""


class ExternalConnectionState(StrEnum):
    ACTIVE = "active"
    NEEDS_RECONNECT = "needs_reconnect"
    """The provider refused a refresh; the person connects again."""
    REVOKED = "revoked"
    """Disconnected: every use is refused and every binding has stopped; the sealed tokens
    stay only until the provider has answered the withdrawal."""


class ExternalConnectionEvent(StrEnum):
    REFRESH_REFUSED = "refresh_refused"
    RECONNECT = "reconnect"
    REVOKE = "revoke"


_S = ExternalConnectionState
_E = ExternalConnectionEvent
CONNECTION_STATE_MACHINE: Final = StateMachine[ExternalConnectionState, ExternalConnectionEvent](
    name="external_connection",
    transitions=[
        Transition(_S.ACTIVE, _E.REFRESH_REFUSED, _S.NEEDS_RECONNECT),
        Transition(_S.ACTIVE, _E.RECONNECT, _S.ACTIVE),
        Transition(_S.NEEDS_RECONNECT, _E.RECONNECT, _S.ACTIVE),
        Transition(_S.REVOKED, _E.RECONNECT, _S.ACTIVE),
        Transition(_S.ACTIVE, _E.REVOKE, _S.REVOKED),
        Transition(_S.NEEDS_RECONNECT, _E.REVOKE, _S.REVOKED),
    ],
)


class BindingState(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"


class BindingEvent(StrEnum):
    REVOKE = "revoke"


BINDING_STATE_MACHINE: Final = StateMachine[BindingState, BindingEvent](
    name="repository_binding",
    transitions=[Transition(BindingState.ACTIVE, BindingEvent.REVOKE, BindingState.REVOKED)],
)


class RemoteRevocation(StrEnum):
    """What the provider said to a revocation; recorded apart from the local stop (D8)."""

    REVOKED = "revoked"
    FAILED = "failed"
    UNSUPPORTED = "unsupported"


class ProviderOff(StrEnum):
    """Why a provider's connections are off; shown to people as a sentence of the web app."""

    NOT_CONFIGURED = "not_configured"
    """The installation has not set the provider up (ADR-0035 D9)."""
    SECRET_UNREADABLE = "secret_unreadable"  # noqa: S105 - a reason, not a secret
    """A secret file is missing, unreadable or invalid; the server log says which kind."""
    VAULT_OFF = "vault_off"
    """No `[vault]` key-encryption key, so tokens cannot be kept encrypted."""


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    """What an adapter really does; an unsupported operation is never pretended."""

    refresh: bool
    revoke: bool
    repository_access: bool


@dataclass(frozen=True, slots=True)
class TokenSet:
    """A person's tokens from a provider. The expiry times are the provider's own."""

    access_token: SecretStr
    access_expires_at: datetime | None
    refresh_token: SecretStr | None
    refresh_expires_at: datetime | None

    def access_due(self, now: datetime, margin: timedelta) -> bool:
        """Whether the access token expires within `margin`."""
        return self.access_expires_at is not None and self.access_expires_at - margin <= now


@dataclass(frozen=True, slots=True)
class UpstreamAccount:
    """The provider's account, keyed by its stable ID; the login is for display."""

    account_id: str
    login: str


@dataclass(frozen=True, slots=True)
class AuthorizedAccount:
    account: UpstreamAccount
    tokens: TokenSet


@dataclass(frozen=True, slots=True)
class RepositoryLocator:
    """A repository on a provider's host, as its Git address names it."""

    host_url: str
    owner: str
    name: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    @property
    def key(self) -> tuple[str, str]:
        """One repository however its address writes owner and name: the host, and
        `github_repository_key`, the rule a pinned module's identity uses too."""
        return self.host_url, github_repository_key(self.owner, self.name)


@dataclass(frozen=True, slots=True)
class RepositoryFacts:
    """What the provider says about a repository someone can see."""

    repository_id: str
    """The provider's stable ID: a rename keeps it."""
    full_name: str
    private: bool


@dataclass(frozen=True, slots=True)
class RepositoryAccess:
    """A short-lived credential for fetching one repository over HTTPS. It goes to
    libgit2's credentials callback only, never into a URL, a file or a message."""

    username: str
    password: SecretStr
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class ExternalConnection:
    id: ExternalConnectionId
    provider_kind: str
    provider_instance: str
    owner_kind: ConnectionOwnerKind
    owner_user_id: UserId
    account: UpstreamAccount
    state: ExternalConnectionState
    revision: int
    """Grows with every change of tokens or state; a refresh writes only on its revision."""
    generation: int
    """Grows with every revocation; a lease taken before it no longer holds."""
    connected_at: datetime
    access_expires_at: datetime | None
    refresh_expires_at: datetime | None
    remote_revocation: RemoteRevocation | None


@dataclass(frozen=True, slots=True)
class RepositoryBinding:
    """One project's source may read one repository through one connection. The person
    who bound it consented, at that time, to copying it for the project's audience."""

    id: RepositoryBindingId
    connection_id: ExternalConnectionId
    project_id: ProjectId
    repository: RepositoryLocator
    repository_id: str
    consented_by: UserId
    consented_at: datetime
    state: BindingState


@dataclass(frozen=True, slots=True)
class RepositoryLease:
    """Access to one repository for one fetch, and what it was granted under."""

    binding_id: RepositoryBindingId | None
    """The project's binding; `None` for a person's own connection, lent for one read."""
    connection_id: ExternalConnectionId
    project_id: ProjectId
    connection_generation: int
    remote: str
    """The only Git address the credential is given for."""
    access: RepositoryAccess


@dataclass(frozen=True, slots=True, kw_only=True)
class SealedTokens:
    """A connection's tokens, sealed by the server's vault; never in plain text."""

    access_token: SealedSecret
    access_expires_at: datetime | None
    refresh_token: SealedSecret | None
    refresh_expires_at: datetime | None


@dataclass(frozen=True, slots=True)
class StoredConnection:
    """A connection as recorded, with its sealed tokens; `None` once revoked and withdrawn."""

    connection: ExternalConnection
    tokens: SealedTokens | None


@dataclass(frozen=True, slots=True)
class ConnectAttempt:
    """A started "Connect", known by the SHA-256 of its one-time `state`."""

    digest: str
    actor: UserId
    provider_kind: str
    code_verifier: SealedSecret
    return_to: str
    expires_at: datetime
