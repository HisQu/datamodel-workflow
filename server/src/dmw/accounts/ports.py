"""Ports of accounts and projects: what the module needs from outside its domain.

App records go through the kernel's `DocumentCollection` port (see `persistence/`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.credentials import Password, PasswordHash, SecretToken
    from dmw.accounts.domain.invitations import Invitation
    from dmw.accounts.domain.sessions import Authentication


class Clock(Protocol):
    def now(self) -> datetime:
        """The current time, timezone-aware in UTC, at millisecond precision (as stored)."""
        ...


class PasswordHasher(Protocol):
    async def hash(self, password: Password) -> PasswordHash: ...

    async def verify(self, password_hash: PasswordHash, password: Password) -> bool:
        """True if `password` matches. A malformed hash is a `DmwError`, not False."""
        ...

    def needs_rehash(self, password_hash: PasswordHash) -> bool:
        """True if the hash was made with other parameters than the configured ones."""
        ...


class IdentityProvider[CredentialsT](Protocol):
    """Proves who someone is. Password login now; OIDC after the MVP (FR-ACCESS-2).

    A provider returns an `Authentication`. Sessions start from that, so adding a
    provider changes neither sessions nor permission checks nor their callers.
    """

    async def authenticate(self, credentials: CredentialsT) -> Authentication:
        """The authenticated user, or `INVALID_CREDENTIALS` / `ACCOUNT_DISABLED`."""
        ...


class InvitationNotifier(Protocol):
    """Delivers an invitation's acceptance token to the invitee, for example by email.

    Not wired in the MVP: the token goes back to the inviter, who passes it on. An email
    adapter implements this port later; `InvitationService` then calls it after issuing.
    """

    async def send_invitation(
        self, invitation: Invitation, acceptance_token: SecretToken
    ) -> None: ...


class SignatureVerifier(Protocol):
    """Checks Ed25519 signatures of connectors (ADR-0009). Only public keys come in."""

    def is_valid_public_key(self, public_key: bytes) -> bool:
        """True if the bytes are a usable Ed25519 public key."""
        ...

    def verify(self, *, public_key: bytes, message: bytes, signature: bytes) -> bool:
        """True if `signature` is the key's signature of `message`; never raises for a
        wrong signature or key."""
        ...
