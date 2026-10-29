"""Ports of accounts and projects: what the module needs from outside its domain.

App records go through the kernel's `DocumentCollection` port (see `persistence/`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.accounts.domain.credentials import Password, PasswordHash
    from dmw.accounts.domain.sessions import Authentication
    from dmw.accounts.email.messages import RenderedEmail
    from dmw.kernel.ids import ProjectId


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


class EmailSender(Protocol):
    """Transmits one rendered mail. Adapters: `none` (records it, sends nothing) and
    `resend` (Resend's HTTP API). Called off the request: `EmailOutbox` sends in the
    background, so a slow or failing service never fails the request that caused the mail.
    Invitations still hand their token to the inviter, as before.
    """

    @property
    def delivers(self) -> bool:
        """True if mail really leaves the server."""
        ...

    async def send(self, email: RenderedEmail) -> None:
        """Send, or raise `DEPENDENCY_UNAVAILABLE`. Never logs the link or the recipient."""
        ...


class OidcEngine(Protocol):
    """The OIDC engine behind DMW's outward sign-in for companion apps (ADR-0024): it runs
    the protocol (codes, keys, tokens); module A decides who is let in and what is released.
    Adapter: Ory Hydra's administration API. Every method raises `DEPENDENCY_UNAVAILABLE`
    when the engine does not answer and `RESOURCE_NOT_FOUND` for an unknown challenge."""

    async def login_request(self, challenge: str) -> EngineLoginRequest: ...

    async def accept_login(self, challenge: str, *, subject: str) -> str:
        """Accept; the engine emits `subject` (the app's pseudonym for the account, never the
        DMW account ID) as `sub`. Nothing is remembered for a later login. Returns the URL
        to send the browser to."""
        ...

    async def reject_login(self, challenge: str, *, reason: str) -> str: ...

    async def consent_request(self, challenge: str) -> EngineConsentRequest: ...

    async def accept_consent(
        self,
        challenge: str,
        *,
        scopes: tuple[str, ...],
        id_token_claims: Mapping[str, object],
        access_token_claims: Mapping[str, object],
    ) -> str:
        """Grant `scopes`; put the claims into the identity token and the (signed JWT)
        access token. Returns the redirect URL."""
        ...

    async def reject_consent(self, challenge: str, *, reason: str) -> str: ...

    async def accept_logout(self, challenge: str) -> str:
        """Confirm a logout the app started (RP-initiated). Returns the redirect URL."""
        ...

    async def revoke_subject(self, subject: str) -> None:
        """End the subject's login sessions, consents and the tokens they issued."""
        ...


@dataclass(frozen=True, slots=True)
class EngineLoginRequest:
    challenge: str
    client_id: str
    requested_scopes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EngineConsentRequest:
    challenge: str
    client_id: str
    subject: str
    requested_scopes: tuple[str, ...]


class SignatureVerifier(Protocol):
    """Checks Ed25519 signatures of connectors (ADR-0009). Only public keys come in."""

    def is_valid_public_key(self, public_key: bytes) -> bool:
        """True if the bytes are a usable Ed25519 public key."""
        ...

    def verify(self, *, public_key: bytes, message: bytes, signature: bytes) -> bool:
        """True if `signature` is the key's signature of `message`; never raises for a
        wrong signature or key."""
        ...


class ProjectDataPurger(Protocol):
    """One module's part of a project's purge (F121): it erases everything it holds for the
    project, through its own records. Modules B, C and D each provide one; the composition
    root hands them to `ProjectLifecycle`."""

    @property
    def purged_data(self) -> str:
        """What it erases, for logs: "Threads", "content", ..."""
        ...

    async def purge_project(self, project_id: ProjectId) -> None:
        """Erase the project's data. Idempotent: a purge cut off runs it again."""
        ...
