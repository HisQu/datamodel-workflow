"""A browser tab's requests stay with the session it knows: every tab shares one session
cookie, so another tab's sign-in replaces it. A request that names another session's tag
than the cookie's is refused before anything is read for it. Fictional accounts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.routes.accounts.dependencies import CSRF_TOKEN_HEADER
from dmw.api.session_tag import SESSION_TAG_HEADER, SESSION_TAG_PARAMETER
from tests.accounts.support import PASSWORD
from tests.api.account_signup import verify_and_approve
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

pytestmark = pytest.mark.mongo_integration

PREFERENCES = "/api/accounts/users/me/preferences"


def _sign_in_with_cookie(client: TestClient, email: str) -> dict[str, str]:
    """The session the sign-in started: its tag and CSRF token."""
    login = client.post(
        "/api/accounts/sessions",
        json={"email": email, "password": PASSWORD.plaintext, "transport": "cookie"},
    )
    assert login.status_code == 201, login.text
    session: dict[str, str] = login.json()["session"]
    return session


def test_a_request_of_a_replaced_session_is_refused(tmp_path: Path) -> None:
    """Spec: Sol re-check 3 P1 (session isolation, 30 Nov): one tab knows the administrator's
    session; another tab signs in as the member and replaces the cookie. The first tab's
    requests, by header or by query parameter, are refused as another session; the second
    tab's go through, and so does a request that names no session (the session check)."""
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        administrator = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        assert _accept(client, _invite(client, administrator, MEMBER_EMAIL)).status_code == 201
        verify_and_approve(client, MEMBER_EMAIL, _bearer(administrator))

        first_tab = _sign_in_with_cookie(client, ADMINISTRATOR_EMAIL)
        assert client.get(
            PREFERENCES, headers={SESSION_TAG_HEADER: first_tab["session_tag"]}
        ).is_success
        second_tab = _sign_in_with_cookie(client, MEMBER_EMAIL)
        assert second_tab["session_tag"] != first_tab["session_tag"]

        by_header = client.get(PREFERENCES, headers={SESSION_TAG_HEADER: first_tab["session_tag"]})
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
            assert refused.status_code == 401, refused.text
            assert refused.json()["code"] == "authentication_required"
            assert refused.json()["details"] == {"reason": "another_session"}
        assert client.get(PREFERENCES).json()["workflow_graph_layout"] == "horizontal"

        assert client.get(
            PREFERENCES, headers={SESSION_TAG_HEADER: second_tab["session_tag"]}
        ).is_success
        assert client.get("/api/accounts/sessions/current").json()["user"]["email"] == MEMBER_EMAIL


def test_a_bearer_session_carries_no_tag(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        current = client.get("/api/accounts/sessions/current", headers=_bearer(token))
        assert current.json()["session_tag"] is None
        # A bearer token names its own session: a tag beside it changes nothing.
        tagged = client.get(PREFERENCES, headers={**_bearer(token), SESSION_TAG_HEADER: "0" * 32})
        assert tagged.is_success, tagged.text
