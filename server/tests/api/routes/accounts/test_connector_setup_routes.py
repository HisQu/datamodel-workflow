"""HTTP connector setup guide of the signed-in user: own only, CSRF-guarded. Fictional data."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.accounts.support import PASSWORD
from tests.api.account_signup import verify_and_approve
from tests.api.browser_tab import act_as_tab_of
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

pytestmark = pytest.mark.mongo_integration

PATH = "/api/accounts/connector-setup"


def test_each_user_moves_only_their_own_guide(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        administrator = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        assert _accept(client, _invite(client, administrator, MEMBER_EMAIL)).status_code == 201
        verify_and_approve(client, MEMBER_EMAIL, _bearer(administrator))
        member = _log_in_with_bearer(client, MEMBER_EMAIL)

        assert client.get(PATH, headers=_bearer(member)).json() == {
            "state": "not_introduced",
            "changed_at": None,
        }
        introduced = client.post(f"{PATH}/introduce", headers=_bearer(member))
        assert introduced.status_code == 200, introduced.text
        assert introduced.json()["state"] == "active"
        assert client.get(PATH, headers=_bearer(member)).json() == introduced.json()
        assert client.get(PATH, headers=_bearer(administrator)).json()["state"] == (
            "not_introduced"
        )

        again = client.post(f"{PATH}/introduce", headers=_bearer(member))
        assert again.status_code == 409
        assert again.json()["code"] == "illegal_state_transition"
        dismissed = client.post(f"{PATH}/dismiss", headers=_bearer(member))
        assert dismissed.json()["state"] == "dismissed"
        assert client.post(f"{PATH}/resume", headers=_bearer(member)).json()["state"] == "active"


def test_the_guide_needs_a_session_and_a_cookie_change_needs_its_csrf_token(
    tmp_path: Path,
) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        assert client.get(PATH).status_code == 401
        login = client.post(
            "/api/accounts/sessions",
            json={
                "email": ADMINISTRATOR_EMAIL,
                "password": PASSWORD.plaintext,
                "transport": "cookie",
            },
        )
        assert login.status_code == 201
        act_as_tab_of(client, login)
        assert client.get(PATH).status_code == 200
        refused = client.post(f"{PATH}/dismiss")
        assert refused.json()["code"] == "csrf_token_invalid"
        assert client.get(PATH).json()["state"] == "not_introduced"
