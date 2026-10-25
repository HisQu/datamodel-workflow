"""HTTP approval boundaries, preferences and history with fictional registrations."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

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

pytestmark = pytest.mark.mongo_integration


def test_without_mail_an_administrator_approves_an_unverified_invited_account(
    tmp_path: Path,
) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        accepted = _accept(client, _invite(client, token, MEMBER_EMAIL))
        assert accepted.json()["user"]["state"] == "pending_verification"
        approved = client.post(
            f"/api/accounts/users/{accepted.json()['user']['id']}/approve", headers=_bearer(token)
        )
        assert approved.status_code == 200
        assert approved.json()["state"] == "active"
        assert _log_in_with_bearer(client, MEMBER_EMAIL)


def test_pending_accounts_have_no_product_session_and_only_installation_admin_can_approve(
    tmp_path: Path,
) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        accepted = _accept(client, _invite(client, token, MEMBER_EMAIL))
        assert accepted.status_code == 201
        assert accepted.json()["user"]["state"] == "pending_verification"
        user_id = accepted.json()["user"]["id"]
        login = client.post(
            "/api/accounts/sessions",
            json={"email": MEMBER_EMAIL, "password": PASSWORD.plaintext, "transport": "cookie"},
        )
        assert login.status_code == 403
        assert login.json()["code"] == "account_pending"
        assert not login.cookies
        assert client.get("/api/projects").status_code == 401
        assert (
            client.post(
                "/api/accounts/users",
                headers=_bearer(token),
                json={"email": "invented@example.org"},
            ).status_code
            == 405
        )
        verify_and_approve(client, MEMBER_EMAIL, _bearer(token))
        member = _log_in_with_bearer(client, MEMBER_EMAIL)
        assert client.get("/api/accounts/users/pending", headers=_bearer(member)).status_code == 403
        assert (
            client.post(
                f"/api/accounts/users/{user_id}/reject", headers=_bearer(member)
            ).status_code
            == 403
        )
        history = client.get("/api/accounts/users/permission-history", headers=_bearer(token))
        assert history.status_code == 200, history.text
        states = [event["state"] for event in history.json() if event["user_id"] == user_id]
        assert states == ["pending_verification", "pending_approval", "active"]
        assert (
            client.get(
                "/api/accounts/users/permission-history", headers=_bearer(member)
            ).status_code
            == 403
        )


def test_admin_notification_preference_is_private_and_requires_csrf(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        path = "/api/accounts/users/me/sign-up-notifications"
        assert client.get(path, headers=_bearer(token)).json() == {"enabled": False}
        changed = client.put(path, headers=_bearer(token), json={"enabled": True})
        assert changed.status_code == 200
        assert client.get(path, headers=_bearer(token)).json() == {"enabled": True}
        login = client.post(
            "/api/accounts/sessions",
            json={
                "email": ADMINISTRATOR_EMAIL,
                "password": PASSWORD.plaintext,
                "transport": "cookie",
            },
        )
        assert login.status_code == 201
        assert client.put(path, json={"enabled": False}).json()["code"] == "csrf_token_invalid"
