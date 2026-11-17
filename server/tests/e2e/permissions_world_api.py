"""The running DMW stack's HTTP API, as the permissions world's fictional people call it
(`tests.e2e.permissions_world`): one call at a time, each with a deadline, as one person after
another. Fictional people only, on a disposable stack."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Final

from dmw.kernel.json_forms.wire import compact_json_text
from tests.support import at

PASSWORD: Final = "fictional-password-1234"  # noqa: S105 - fictional, a disposable stack's
"""Every persona's password: fictional, for a disposable stack only."""
TIMEOUT_SECONDS: Final = 60


def text_of(value: object) -> str:
    assert isinstance(value, str), value
    return value


class StackApi:
    """The stack's API as one fictional person after another, with a deadline per call."""

    def __init__(self, origin: str) -> None:
        self._origin = origin.rstrip("/")

    def call(
        self,
        method: str,
        path: str,
        body: object = None,
        *,
        status: int = 200,
        token: str | None = None,
    ) -> object:
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(  # noqa: S310 - the sandbox's own stack
            f"{self._origin}/api{path}",
            data=None if body is None else compact_json_text(body).encode("utf-8"),
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
                answered, content = response.status, response.read()
        except urllib.error.HTTPError as refused:
            answered, content = refused.code, refused.read()
        assert answered == status, f"{method} {path}: {answered} {content.decode('utf-8')}"
        return json.loads(content) if content else None

    def sign_in(self, email: str) -> str:
        session = self.call(
            "POST",
            "/accounts/sessions",
            {"email": email, "password": PASSWORD, "transport": "bearer"},
            status=201,
        )
        return text_of(at(session, "session_token"))

    def invite(
        self,
        token: str,
        email: str,
        *,
        groups: tuple[str, ...] = (),
        account_role: str = "member",
    ) -> str:
        """An invitation carrying `groups` (GS-7); a project's group carries its project."""
        body = {"email": email, "account_role": account_role, "groups": list(groups)}
        issued = self.call("POST", "/accounts/invitations", body, status=201, token=token)
        return text_of(at(issued, "acceptance_token"))

    def accept(self, acceptance_token: str, name: str) -> object:
        body = {"acceptance_token": acceptance_token, "password": PASSWORD, "display_name": name}
        return self.call("POST", "/accounts/invitations/acceptance", body, status=201)


def grant_list(
    *permissions: str, curating: list[str] | tuple[str, ...] = ()
) -> list[dict[str, str | None]]:
    grants: list[dict[str, str | None]] = [
        {"permission": permission, "item_kind": None} for permission in permissions
    ]
    grants += [{"permission": "curate", "item_kind": kind} for kind in curating]
    return grants
