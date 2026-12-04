"""The GitHub App's JWT: RS256, signed by joserfc (Authlib's JOSE library) with the App's
private key. It only asks GitHub for installation tokens; it never fetches Git.

GitHub accepts at most 10 minutes; `iat` lies 60 s in the past against clock drift, and the
token lives 9 minutes, as v1 did (`legacy/dmw/datamodel-workflow-refactor/src/
datamodel_workflow/runtime/github_auth.py`).
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final, final, override

from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import RSAKey

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import datetime

_BACKDATED: Final = timedelta(seconds=60)
_LIFETIME: Final = timedelta(minutes=9)


@final
class AppJwtSigner:
    __slots__ = ("_app_id", "_key")

    def __init__(self, *, app_id: str, private_key_pem: bytes) -> None:
        try:
            self._key = RSAKey.import_key(private_key_pem)
        except (JoseError, ValueError, TypeError):
            raise DmwError(
                ErrorCode.CONFIGURATION_INVALID,
                "The GitHub App's private key file does not hold an RSA private key.",
                details={"setting": "accounts.external_connections.github.private_key_file"},
            ) from None
        if not self._key.is_private:
            raise DmwError(
                ErrorCode.CONFIGURATION_INVALID,
                "The GitHub App's private key file holds a public key.",
                details={"setting": "accounts.external_connections.github.private_key_file"},
            )
        self._app_id = app_id

    @override
    def __repr__(self) -> str:
        return f"AppJwtSigner(app_id={self._app_id})"

    def token(self, now: datetime) -> str:
        issued = int((now - _BACKDATED).timestamp())
        return jwt.encode(
            {"alg": "RS256"},
            {"iat": issued, "exp": int((now + _LIFETIME).timestamp()), "iss": self._app_id},
            self._key,
        )
