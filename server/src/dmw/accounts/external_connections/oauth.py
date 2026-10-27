"""OAuth 2.0 client mechanics on Authlib (BSD-3-Clause), shared by every provider adapter:
the authorization code flow with PKCE (S256), the token request bodies and the token
response (RFC 6749, RFC 7636, RFC 9700). DMW keeps the tokens; Authlib keeps none.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

from authlib.common.security import generate_token
from authlib.oauth2.rfc6749.parameters import prepare_grant_uri, prepare_token_request
from authlib.oauth2.rfc7636 import create_s256_code_challenge
from pydantic import BaseModel, ConfigDict, SecretStr

from dmw.accounts.external_connections.model import TokenSet

if TYPE_CHECKING:
    from datetime import datetime

_STATE_LENGTH: Final = 43
_CODE_VERIFIER_LENGTH: Final = 64
"""RFC 7636: 43 to 128 unreserved characters."""


def new_state() -> str:
    return generate_token(_STATE_LENGTH)


def new_code_verifier() -> str:
    return generate_token(_CODE_VERIFIER_LENGTH)


def authorization_url(
    endpoint: str,
    *,
    client_id: str,
    redirect_uri: str,
    state: str,
    code_verifier: str,
) -> str:
    return prepare_grant_uri(
        endpoint,
        client_id,
        "code",
        redirect_uri=redirect_uri,
        state=state,
        code_challenge=create_s256_code_challenge(code_verifier),
        code_challenge_method="S256",
    )


def code_exchange_body(
    *, code: str, redirect_uri: str, client_id: str, client_secret: str, code_verifier: str
) -> bytes:
    return prepare_token_request(
        "authorization_code",
        code=code,
        redirect_uri=redirect_uri,
        client_id=client_id,
        client_secret=client_secret,
        code_verifier=code_verifier,
    ).encode()


def refresh_body(*, refresh_token: str, client_id: str, client_secret: str) -> bytes:
    return prepare_token_request(
        "refresh_token",
        refresh_token=refresh_token,
        client_id=client_id,
        client_secret=client_secret,
    ).encode()


class TokenResponse(BaseModel):
    """A token endpoint's answer; providers add fields, which are ignored. Some (GitHub)
    report an error with status 200, so `error` is checked before the tokens."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    access_token: SecretStr | None = None
    expires_in: int | None = None
    refresh_token: SecretStr | None = None
    refresh_token_expires_in: int | None = None
    error: str | None = None

    def token_set(self, now: datetime) -> TokenSet | None:
        """The tokens, with absolute expiry times; `None` for an error or no token."""
        if self.error is not None or self.access_token is None:
            return None
        return TokenSet(
            access_token=self.access_token,
            access_expires_at=_after(now, self.expires_in),
            refresh_token=self.refresh_token,
            refresh_expires_at=_after(now, self.refresh_token_expires_in),
        )


def _after(now: datetime, seconds: int | None) -> datetime | None:
    return None if seconds is None else now + timedelta(seconds=seconds)
