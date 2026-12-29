"""Passwords, password hashes and opaque tokens. None of them shows its value in `repr`.

Tokens are 32 random bytes in URL-safe Base64 behind a prefix that names their purpose,
so secret scanners and people can tell them apart. Only their SHA-256 digest is stored:
the token has full entropy, so a slow hash adds nothing.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from dmw.accounts.domain.values import invalid_value

if TYPE_CHECKING:
    from dmw.accounts.domain.identifiers import SessionId
    from dmw.kernel.config import AccountsSettings

TOKEN_RANDOM_BYTES: Final = 32
_CSRF_DERIVATION_LABEL: Final = b"dmw-csrf-token-v1"
_SESSION_TAG_LABEL: Final = "dmw-session-tag-v1:"


@dataclass(frozen=True, slots=True)
class Password:
    """A plaintext password. It exists only in memory, only while a request needs it."""

    plaintext: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class PasswordHash:
    """An encoded Argon2id hash, including its parameters and salt."""

    encoded: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class PasswordPolicy:
    minimum_length: int
    maximum_length: int

    @classmethod
    def from_settings(cls, settings: AccountsSettings) -> Self:
        return cls(
            minimum_length=settings.password_minimum_length,
            maximum_length=settings.password_maximum_length,
        )

    def check(self, password: Password) -> None:
        """Raise `INVALID_VALUE` if `password` breaks the policy."""
        length = len(password.plaintext)
        if length < self.minimum_length:
            raise invalid_value(
                field="password",
                rule="minimum_length",
                message=f"A password has at least {self.minimum_length} characters.",
                limit=self.minimum_length,
            )
        if length > self.maximum_length:
            raise invalid_value(
                field="password",
                rule="maximum_length",
                message=f"A password has at most {self.maximum_length} characters.",
                limit=self.maximum_length,
            )


class TokenPurpose(StrEnum):
    """What a token is for. The value is the token's prefix."""

    SESSION = "dmws_"
    INVITATION = "dmwi_"
    JOIN_LINK = "dmwj_"
    """A shareable link into a project's group, used by many until it expires, is used up or
    revoked (#192.2)."""
    DEVICE_CODE = "dmwd_"
    """A connector's proof, while it is being paired, that it asked for that pairing."""
    PAIRING_TICKET = "dmwp_"
    """The account's approval, given ahead in its own signed-in page, of pairing the PC its
    "Connect this PC" link opens on (F122)."""
    MCP = "dmwm_"
    """The MCP endpoint's token for one agent session of one Thread (ADR-0009)."""
    EMAIL_VERIFICATION = "dmwv_"
    """The link in a verification mail: proves the owner reads the email."""
    PASSWORD_RESET = "dmwr_"  # noqa: S105 - a token prefix, not a password
    """The link in a password reset mail."""


@dataclass(frozen=True, slots=True)
class TokenDigest:
    """SHA-256 of a token, in lowercase hexadecimal. What the database stores."""

    hexadecimal: str


@dataclass(frozen=True, slots=True)
class SecretToken:
    """An opaque bearer secret: a session token, an invitation token or a setup token."""

    value: str = field(repr=False)

    @classmethod
    def issue(cls, purpose: TokenPurpose) -> Self:
        return cls(purpose.value + secrets.token_urlsafe(TOKEN_RANDOM_BYTES))

    def digest(self) -> TokenDigest:
        return TokenDigest(hashlib.sha256(self.value.encode("utf-8")).hexdigest())

    def has_purpose(self, purpose: TokenPurpose) -> bool:
        return self.value.startswith(purpose.value)

    def matches(self, other: SecretToken) -> bool:
        """Constant-time comparison, for secrets that are not looked up by digest."""
        return hmac.compare_digest(self.digest().hexadecimal, other.digest().hexadecimal)


def csrf_token_for(session_token: SecretToken) -> str:
    """The CSRF token of a cookie session: an HMAC keyed with the session token.

    The browser's script cannot read the HttpOnly cookie, so it gets this value from the
    login response and sends it back in a header. A cross-site page knows neither. The
    server recomputes it from the cookie, so nothing extra is stored.
    """
    return hmac.new(
        session_token.value.encode("utf-8"), _CSRF_DERIVATION_LABEL, hashlib.sha256
    ).hexdigest()


def csrf_token_matches(session_token: SecretToken, presented: str) -> bool:
    return hmac.compare_digest(csrf_token_for(session_token), presented)


def session_tag_for(session_id: SessionId) -> str:
    """A cookie session's tag: a hash of its ID, which tells sessions apart and grants nothing.

    The browser's cookie is shared by every tab, so another tab's sign-in replaces it. A tab
    sends the tag of the session it knows with each request, and the server refuses a request
    whose cookie holds another session. Not a secret: it may travel in a URL.
    """
    return hashlib.sha256(f"{_SESSION_TAG_LABEL}{session_id}".encode()).hexdigest()[:32]
