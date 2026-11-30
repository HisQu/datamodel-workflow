"""A browser tab's requests stay with the session it knows: every tab shares one session
cookie, so another tab's sign-in replaces it. A cookie request names its tab's session, and one
that names another session, or none, is refused before anything is read for it; only the
session check may come untagged. Fictional accounts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.browser_sessions import SESSION_TAG_HEADER, SESSION_TAG_PARAMETER
from dmw.api.routes.accounts.dependencies import CSRF_TOKEN_HEADER
from tests.accounts.support import PASSWORD
from tests.api.account_signup import verify_and_approve
from tests.api.browser_tab import tab_headers
from tests.api.routes.accounts.test_accounts_routes import (
    ADMINISTRATOR_EMAIL,
    MEMBER_EMAIL,
    _accept,
    _bearer,
    _invite,
    _log_in_with_bearer,
    _open_client,
    _set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from httpx2 import Response

pytestmark = pytest.mark.mongo_integration

PREFERENCES: Final = "/api/accounts/users/me/preferences"
CURRENT_SESSION: Final = "/api/accounts/sessions/current"
BRIDGE: Final = "/api/accounts/companion/login?login_challenge=fictional-challenge"
# A sign-in engine that never answers: a request that reaches it fails as unavailable.
COMPANION_SIGN_IN: Final = """
[accounts.companion_identity]
engine_admin_url = "http://127.0.0.1:9"
issuer = "https://auth.example.invalid"

[[accounts.companion_identity.apps]]
app_id = "researchspace"
client_id = "fictional-researchspace"
scopes = ["openid", "profile"]
roles = []
service_token_sha256 = ""
"""


def _two_accounts(client: TestClient) -> None:
    _set_up_administrator(client)
    administrator = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
    assert _accept(client, _invite(client, administrator, MEMBER_EMAIL)).status_code == 201
    verify_and_approve(client, MEMBER_EMAIL, _bearer(administrator))


def _sign_in_with_cookie(client: TestClient, email: str) -> dict[str, str]:
    """The session the sign-in started: its tag and CSRF token."""
    login = client.post(
        "/api/accounts/sessions",
        json={"email": email, "password": PASSWORD.plaintext, "transport": "cookie"},
    )
    assert login.status_code == 201, login.text
    session: dict[str, str] = login.json()["session"]
    return session


def _assert_refused(response: Response, reason: str) -> None:
    body = response.json()
    assert (response.status_code, body["code"], body["details"]) == (
        401,
        "authentication_required",
        {"reason": reason},
    ), body


def test_a_cookie_request_must_name_the_tabs_own_session(tmp_path: Path) -> None:
    """Spec: Sol re-checks 3 and 4 P1 (session isolation, 30 Nov): one tab knows the
    administrator's session; another tab signs in as the member and replaces the cookie. The
    first tab's requests, by header or query parameter, are refused as another session; a
    request naming no session is refused as such. The second tab's go through, and so does
    the session check, by which a tab learns its session."""
    with _open_client(tmp_path) as client:
        _two_accounts(client)
        first_tab = _sign_in_with_cookie(client, ADMINISTRATOR_EMAIL)
        assert client.get(PREFERENCES, headers=tab_headers(first_tab["session_tag"])).is_success
        second_tab = _sign_in_with_cookie(client, MEMBER_EMAIL)
        assert second_tab["session_tag"] != first_tab["session_tag"]

        by_header = client.get(PREFERENCES, headers=tab_headers(first_tab["session_tag"]))
        by_parameter = client.get(
            PREFERENCES, params={SESSION_TAG_PARAMETER: first_tab["session_tag"]}
        )
        change = client.patch(
            PREFERENCES,
            headers={
                SESSION_TAG_HEADER: first_tab["session_tag"],
                CSRF_TOKEN_HEADER: second_tab["csrf_token"],
            },
            json={"workflow_graph_layout": "vertical"},
        )
        for refused in (by_header, by_parameter, change):
            _assert_refused(refused, "another_session")
        _assert_refused(client.get(PREFERENCES), "session_tag_required")

        own = client.get(PREFERENCES, headers=tab_headers(second_tab["session_tag"]))
        assert own.json()["workflow_graph_layout"] == "horizontal"
        checked = client.get(CURRENT_SESSION)
        assert checked.json()["user"]["email"] == MEMBER_EMAIL
        assert checked.json()["session_tag"] == second_tab["session_tag"]
        _assert_refused(
            client.get(CURRENT_SESSION, headers=tab_headers(first_tab["session_tag"])),
            "another_session",
        )


def test_a_late_sign_out_of_one_tab_leaves_another_tabs_new_session(tmp_path: Path) -> None:
    """Spec: Sol re-check 4 P2: the first tab sends its sign-out; before the answer arrives,
    another tab signs in. The late answer ends the first session only: the shared cookie keeps
    the new session, which goes on working."""
    with _open_client(tmp_path) as client:
        _two_accounts(client)
        first_tab = _sign_in_with_cookie(client, ADMINISTRATOR_EMAIL)
        # Built now, it carries the cookie of the first tab's session, as the browser sent it.
        sign_out = client.build_request(
            "DELETE",
            CURRENT_SESSION,
            headers=tab_headers(first_tab["session_tag"], csrf_token=first_tab["csrf_token"]),
        )
        first_cookie = client.cookies.get("dmw_session")
        second_tab = _sign_in_with_cookie(client, MEMBER_EMAIL)
        # Its answer arrives last, and the browser applies it to the shared cookie.
        assert client.send(sign_out).status_code == 204

        assert client.cookies.get("dmw_session") not in {None, first_cookie}
        after = client.get(PREFERENCES, headers=tab_headers(second_tab["session_tag"]))
        assert after.status_code == 200, after.text
        client.cookies.set("dmw_session", str(first_cookie))
        ended = client.get(CURRENT_SESSION)
        assert ended.status_code == 401, ended.text


def test_the_companion_bridge_signs_in_only_the_tabs_own_session(tmp_path: Path) -> None:
    """Spec: Sol re-check 4 P1: the companion sign-in bridge binds its session like every
    other request. Without a tag (the engine's own redirect) or with another session's, it
    sends the browser to the sign-in page, which continues with its tab's session; it never
    signs a companion app in as the cookie's account on its own. The tab's own session goes
    on to the sign-in engine (down here, so it answers as unavailable)."""
    with _open_client(tmp_path, COMPANION_SIGN_IN) as client:
        _two_accounts(client)
        first_tab = _sign_in_with_cookie(client, ADMINISTRATOR_EMAIL)
        second_tab = _sign_in_with_cookie(client, MEMBER_EMAIL)
        for continuation in (
            BRIDGE,
            f"{BRIDGE}&{SESSION_TAG_PARAMETER}={first_tab['session_tag']}",
        ):
            sent = client.get(continuation, follow_redirects=False)
            assert sent.status_code == 303, sent.text
            assert sent.headers["location"].startswith("/login?companion_login=")
        own = client.get(
            f"{BRIDGE}&{SESSION_TAG_PARAMETER}={second_tab['session_tag']}",
            follow_redirects=False,
        )
        assert own.status_code == 503, own.text
        assert own.json()["code"] == "dependency_unavailable"


def test_a_bearer_session_carries_no_tag(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        current = client.get(CURRENT_SESSION, headers=_bearer(token))
        assert current.json()["session_tag"] is None
        # A bearer token names its own session: a tag beside it changes nothing.
        tagged = client.get(PREFERENCES, headers={**_bearer(token), SESSION_TAG_HEADER: "0" * 32})
        assert tagged.is_success, tagged.text
