"""A browser tab's requests stay with the session it knows: every tab shares one session
cookie, so another tab's sign-in replaces it. A cookie request names its tab's session, and one
that names another session, or none, is refused before anything is read for it; only the
session check may come untagged. Fictional accounts only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final, override
from urllib.parse import quote

import pytest

from dmw.accounts import CompanionAppId
from dmw.api.browser_sessions import SESSION_TAG_HEADER, SESSION_TAG_PARAMETER
from dmw.api.resources import ApplicationResources
from dmw.api.routes.accounts.dependencies import CSRF_TOKEN_HEADER
from tests.accounts.support import PASSWORD
from tests.accounts.test_companion_identity import CLIENT_ID, FakeEngine
from tests.api.account_signup import verify_and_approve
from tests.api.browser_tab import expire_every_session, tab_headers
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
CHALLENGE: Final = "fictional-challenge"
BRIDGE: Final = f"/api/accounts/companion/login?login_challenge={CHALLENGE}"
ISSUER: Final = "https://auth.example.invalid"
# The engine's address is never called: the test puts a recording engine in its place.
COMPANION_SIGN_IN: Final = f"""
[accounts.companion_identity]
engine_admin_url = "http://127.0.0.1:9"
issuer = "{ISSUER}"

[[accounts.companion_identity.apps]]
app_id = "researchspace"
client_id = "{CLIENT_ID}"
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


# Another session's tag: the tab's session ended. No tag: a tab of a build from before tags,
# which reads a malformed request as a sign to offer the newer build's reload (F89).
_REFUSALS: Final = {
    "another_session": (401, "authentication_required"),
    "session_tag_required": (400, "malformed_request"),
}


def _assert_refused(response: Response, reason: str) -> None:
    body = response.json()
    assert (response.status_code, body["code"], body["details"]) == (
        *_REFUSALS[reason],
        {"reason": reason},
    ), body


def test_a_cookie_request_must_name_the_tabs_own_session(tmp_path: Path) -> None:
    """Spec: Sol re-checks 3 and 4 P1 (session isolation, 30 Nov): one tab knows the
    administrator's session; another tab signs in as the member and replaces the cookie. The
    first tab's requests, by header or query parameter, are refused as another session; a
    request naming no session is refused as malformed. The second tab's go through, and so does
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


class _BrowserEngine(FakeEngine):
    """The recording engine, sending the browser to addresses on the engine's own host, as
    the real one does: the HTTP client reads every redirect's address."""

    @override
    async def accept_login(self, challenge: str, *, subject: str) -> str:
        return f"{ISSUER}/{await super().accept_login(challenge, subject=subject)}"

    @override
    async def reject_login(self, challenge: str, *, reason: str) -> str:
        return f"{ISSUER}/{await super().reject_login(challenge, reason=reason)}"


def test_the_companion_bridge_signs_in_only_the_tabs_own_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: Sol re-checks 4 and 5 P1: the companion sign-in bridge binds its session like
    every other request. The engine's own redirect names no tab, so it goes to the sign-in
    page, which asks the person before it continues with its tab's session. A continuation
    naming a session the cookie no longer holds (another tab signed in since) ends: the engine
    is told no, and no account reaches it. The tab's own session signs its account in."""
    engine = _BrowserEngine()
    monkeypatch.setattr("dmw.accounts.services.module.HydraEngine", lambda _url: engine)
    with _open_client(tmp_path, COMPANION_SIGN_IN) as client:
        _two_accounts(client)
        first_tab = _sign_in_with_cookie(client, ADMINISTRATOR_EMAIL)
        second_tab = _sign_in_with_cookie(client, MEMBER_EMAIL)

        untagged = client.get(BRIDGE, follow_redirects=False)
        assert (untagged.status_code, untagged.headers["location"]) == (
            303,
            f"/login?companion_login={quote(BRIDGE, safe='')}",
        )
        stale = client.get(
            f"{BRIDGE}&{SESSION_TAG_PARAMETER}={first_tab['session_tag']}",
            follow_redirects=False,
        )
        assert (stale.status_code, stale.headers["location"]) == (
            303,
            f"{ISSUER}/rejected:{CHALLENGE}",
        )
        assert (engine.accepted_logins, engine.rejected) == ([], ["another_session"])

        own = client.get(
            f"{BRIDGE}&{SESSION_TAG_PARAMETER}={second_tab['session_tag']}",
            follow_redirects=False,
        )
        assert (own.status_code, own.headers["location"]) == (303, f"{ISSUER}/accepted:{CHALLENGE}")
        assert [_account_of(client, subject) for subject in engine.accepted_logins] == [
            MEMBER_EMAIL
        ]


@pytest.mark.parametrize("lost", ["missing", "expired"])
def test_a_continuation_whose_session_is_gone_ends_at_the_bridge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lost: str
) -> None:
    """Spec: Sol re-check 6 P1: the sign-in page continues to the bridge naming its tab's
    session. When that session can't be read any more (its cookie is gone, or it expired),
    the continuation ends: the engine is told no, and the browser is not sent to sign in
    again, where the original sign-in could go on as another account."""
    engine = _BrowserEngine()
    monkeypatch.setattr("dmw.accounts.services.module.HydraEngine", lambda _url: engine)
    with _open_client(tmp_path, COMPANION_SIGN_IN) as client:
        _set_up_administrator(client)
        tab = _sign_in_with_cookie(client, ADMINISTRATOR_EMAIL)
        if lost == "missing":
            client.cookies.clear()
        else:
            expire_every_session(monkeypatch)

        continued = client.get(
            f"{BRIDGE}&{SESSION_TAG_PARAMETER}={tab['session_tag']}", follow_redirects=False
        )
        assert (continued.status_code, continued.headers["location"]) == (
            303,
            f"{ISSUER}/rejected:{CHALLENGE}",
        )
        assert (engine.accepted_logins, engine.rejected) == ([], ["session_ended"])


def test_an_empty_tag_names_a_session_and_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: Sol review of the browser-session table (P2): a tag sent empty, by header or by
    query parameter, still names a session, which no session is: refused at the API, and at
    a browser entry the engine is told no. It never reads as naming none, which would ask
    "Continue as …?" for whichever account the cookie holds."""
    engine = _BrowserEngine()
    monkeypatch.setattr("dmw.accounts.services.module.HydraEngine", lambda _url: engine)
    with _open_client(tmp_path, COMPANION_SIGN_IN) as client:
        _set_up_administrator(client)
        _sign_in_with_cookie(client, ADMINISTRATOR_EMAIL)
        # The query is written out: a client's `params` would replace the bridge's own.
        empty_parameter = f"{SESSION_TAG_PARAMETER}="
        transports: tuple[tuple[dict[str, str], str, str], ...] = (
            ({SESSION_TAG_HEADER: ""}, PREFERENCES, BRIDGE),
            ({}, f"{PREFERENCES}?{empty_parameter}", f"{BRIDGE}&{empty_parameter}"),
        )
        for headers, api_request, entry_request in transports:
            _assert_refused(client.get(api_request, headers=headers), "another_session")
            entry = client.get(entry_request, headers=headers, follow_redirects=False)
            assert entry.status_code == 303, entry.text
            assert entry.headers["location"] == f"{ISSUER}/rejected:{CHALLENGE}"
        assert (engine.accepted_logins, engine.rejected) == ([], ["another_session"] * 2)


def _account_of(client: TestClient, subject: str) -> str:
    """The email of the account the engine was given `subject` for."""
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    actor = client.portal.call(
        partial(
            resources.accounts.companion_identity.resolve_actor,
            CompanionAppId("researchspace"),
            issuer=ISSUER,
            subject=subject,
        )
    )
    return str(actor.user.email)


def test_a_bearer_session_carries_no_tag(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        current = client.get(CURRENT_SESSION, headers=_bearer(token))
        assert current.json()["session_tag"] is None
        # A bearer token names its own session: a tag beside it changes nothing.
        tagged = client.get(PREFERENCES, headers={**_bearer(token), SESSION_TAG_HEADER: "0" * 32})
        assert tagged.is_success, tagged.text
