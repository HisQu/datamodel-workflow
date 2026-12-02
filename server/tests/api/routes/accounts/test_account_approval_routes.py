"""HTTP approval boundaries, preferences and history with fictional registrations."""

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

    from fastapi.testclient import TestClient

pytestmark = pytest.mark.mongo_integration


def _register(client: TestClient) -> str:
    """A sign-up of `MEMBER_EMAIL` that waits for its email and an administrator."""
    registered = client.post(
        "/api/accounts/registrations",
        json={
            "email": MEMBER_EMAIL,
            "password": PASSWORD.plaintext,
            "display_name": "Bo Member",
            "locale": "en",
        },
    )
    assert registered.status_code == 202, registered.text
    return MEMBER_EMAIL


def _pending_user_id(client: TestClient, administrator_token: str) -> str:
    pending = client.get("/api/accounts/users/pending", headers=_bearer(administrator_token))
    assert pending.status_code == 200, pending.text
    return str(next(user["id"] for user in pending.json() if user["email"] == MEMBER_EMAIL))


def test_an_administrators_invitation_is_active_on_acceptance_without_mail(
    tmp_path: Path,
) -> None:
    """F133 (PP-D1, PP-D2): an account administrator's invitation is the approval; where the
    server sends no mail, accepting it activates the account, and nothing waits."""
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        accepted = _accept(client, _invite(client, token, MEMBER_EMAIL))
        assert accepted.status_code == 201, accepted.text
        assert accepted.json()["user"]["state"] == "active"
        assert accepted.json()["waits_for"] is None
        assert client.get("/api/accounts/users/pending", headers=_bearer(token)).json() == []
        assert _log_in_with_bearer(client, MEMBER_EMAIL)


def test_without_mail_an_administrator_approves_an_unverified_registration(
    tmp_path: Path,
) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        _register(client)
        (pending,) = client.get("/api/accounts/users/pending", headers=_bearer(token)).json()
        assert (pending["state"], pending["waits_for"]) == ("pending_verification", "approval")
        assert pending["invitation"] is None
        approved = client.post(
            f"/api/accounts/users/{pending['id']}/approve", headers=_bearer(token)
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
        _register(client)
        user_id = _pending_user_id(client, token)
        login = client.post(
            "/api/accounts/sessions",
            json={"email": MEMBER_EMAIL, "password": PASSWORD.plaintext, "transport": "cookie"},
        )
        assert login.status_code == 403
        assert login.json()["code"] == "account_pending"
        assert login.json()["details"]["waits_for"] == "approval"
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
        act_as_tab_of(client, login)
        assert client.put(path, json={"enabled": False}).json()["code"] == "csrf_token_invalid"
