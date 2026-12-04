"""`OidcEngine` adapter: Ory Hydra's administration API (v2), as in ADR-0024.

The administration URL is private to the server; no browser reaches it. Requests go through
the kernel's outward HTTP client. Bodies and challenges never reach a log line or an error
message.
"""

from __future__ import annotations

import json
import urllib.parse
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.ports import EngineConsentRequest, EngineLoginRequest
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.provider_http import NoAnswer, OutwardRequest, ProviderHttp

if TYPE_CHECKING:
    from collections.abc import Mapping

_REQUEST_TIMEOUT_SECONDS: Final = 10
_ADMIN_PATH: Final = "/admin/oauth2/auth"


@final
class HydraEngine:
    __slots__ = ("_admin_url", "_http")

    def __init__(self, admin_url: str) -> None:
        self._admin_url = admin_url.rstrip("/")
        self._http = ProviderHttp(
            provider="The sign-in engine", timeout_seconds=_REQUEST_TIMEOUT_SECONDS
        )

    async def login_request(self, challenge: str) -> EngineLoginRequest:
        body = await self._call("GET", "/requests/login", {"login_challenge": challenge})
        return EngineLoginRequest(
            challenge=challenge,
            client_id=str(_object(body, "client").get("client_id", "")),
            requested_scopes=tuple(_strings(body.get("requested_scope"))),
        )

    async def accept_login(self, challenge: str, *, subject: str) -> str:
        body = await self._call(
            "PUT",
            "/requests/login/accept",
            {"login_challenge": challenge},
            {"subject": subject, "remember": False},
        )
        return _redirect(body)

    async def reject_login(self, challenge: str, *, reason: str) -> str:
        body = await self._call(
            "PUT",
            "/requests/login/reject",
            {"login_challenge": challenge},
            {"error": "access_denied", "error_description": reason},
        )
        return _redirect(body)

    async def consent_request(self, challenge: str) -> EngineConsentRequest:
        body = await self._call("GET", "/requests/consent", {"consent_challenge": challenge})
        return EngineConsentRequest(
            challenge=challenge,
            client_id=str(_object(body, "client").get("client_id", "")),
            subject=str(body.get("subject", "")),
            requested_scopes=tuple(_strings(body.get("requested_scope"))),
        )

    async def accept_consent(
        self,
        challenge: str,
        *,
        scopes: tuple[str, ...],
        id_token_claims: Mapping[str, object],
        access_token_claims: Mapping[str, object],
    ) -> str:
        body = await self._call(
            "PUT",
            "/requests/consent/accept",
            {"consent_challenge": challenge},
            {
                "grant_scope": list(scopes),
                "remember": False,
                "session": {
                    "id_token": dict(id_token_claims),
                    "access_token": dict(access_token_claims),
                },
            },
        )
        return _redirect(body)

    async def reject_consent(self, challenge: str, *, reason: str) -> str:
        body = await self._call(
            "PUT",
            "/requests/consent/reject",
            {"consent_challenge": challenge},
            {"error": "access_denied", "error_description": reason},
        )
        return _redirect(body)

    async def accept_logout(self, challenge: str) -> str:
        body = await self._call("PUT", "/requests/logout/accept", {"logout_challenge": challenge})
        return _redirect(body)

    async def revoke_subject(self, subject: str) -> None:
        await self._call("DELETE", "/sessions/login", {"subject": subject})
        await self._call("DELETE", "/sessions/consent", {"subject": subject, "all": "true"})

    async def _call(
        self,
        method: str,
        path: str,
        query: Mapping[str, str],
        body: Mapping[str, object] | None = None,
    ) -> dict[str, object]:
        answer = await self._http.exchange(
            _hydra_request(self._admin_url, method, path, query, body)
        )
        if isinstance(answer, NoAnswer):
            raise _unavailable()
        if answer.status in {404, 410}:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The sign-in request is unknown or has expired; start it again from the app.",
                details={"resource_kind": "companion_sign_in"},
            )
        if not answer.succeeded or answer.body_failure is not None:
            raise _unavailable()
        if not answer.body:
            return {}
        try:
            decoded = json.loads(answer.body)
        except ValueError:
            raise _unavailable() from None
        return decoded if isinstance(decoded, dict) else {}


def _hydra_request(
    admin_url: str,
    method: str,
    path: str,
    query: Mapping[str, str],
    body: Mapping[str, object] | None,
) -> OutwardRequest:
    return OutwardRequest(
        method,
        f"{admin_url}{_ADMIN_PATH}{path}?{urllib.parse.urlencode(query)}",
        {"Content-Type": "application/json", "Accept": "application/json"},
        compact_json_text(body).encode() if body is not None else None,
    )


def _unavailable() -> DmwError:
    return DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The sign-in engine did not answer.")


def _object(body: Mapping[str, object], key: str) -> Mapping[str, object]:
    value = body.get(key)
    return value if isinstance(value, dict) else {}


def _strings(value: object) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _redirect(body: Mapping[str, object]) -> str:
    target = body.get("redirect_to")
    if not isinstance(target, str) or not target:
        raise _unavailable()
    return target
