"""HTTP pictures (F14): own picture set and removed, anyone signed in reads it, the rule
refuses what it must, and a versioned URL is kept for good. Fictional data."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.images import PICTURE_MAXIMUM_BYTES
from tests.accounts.support import PASSWORD
from tests.api.browser_tab import act_as_tab_of
from tests.api.routes.accounts.test_accounts_routes import (
    ADMINISTRATOR_EMAIL,
    _assert_problem,
    _bearer,
    _log_in_new_member,
    _log_in_with_bearer,
    _open_client,
    _set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient

pytestmark = pytest.mark.mongo_integration

OWN = "/api/accounts/users/me/avatar"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x01" * 64


def _user_id(client: TestClient, token: str) -> str:
    user_id: str = client.get("/api/accounts/sessions/current", headers=_bearer(token)).json()[
        "user"
    ]["id"]
    return user_id


def test_a_picture_is_set_read_by_others_and_removed(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        member = _log_in_new_member(client)
        administrator = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        avatar = f"/api/accounts/users/{_user_id(client, member)}/avatar"
        assert client.get(avatar, headers=_bearer(administrator)).json() == {"version": None}
        _assert_problem(
            client.get(f"{avatar}/picture", headers=_bearer(administrator)),
            status=404,
            code="resource_not_found",
        )

        uploaded = client.put(OWN, headers=_bearer(member), content=PNG)
        assert uploaded.status_code == 200, uploaded.text
        version = uploaded.json()["version"]
        assert client.get(avatar, headers=_bearer(administrator)).json() == {"version": version}

        shown = client.get(f"{avatar}/picture?version={version}", headers=_bearer(administrator))
        assert shown.content == PNG
        assert shown.headers["content-type"] == "image/png"
        # Spec: Sol re-check 4 (session isolation, 30 Nov): a browser asks for a picture again
        # every time, so a kept copy never shows it without the session check.
        assert shown.headers["cache-control"] == "private, no-cache"
        assert shown.headers["etag"] == f'"{version}"'

        assert client.delete(OWN, headers=_bearer(member)).status_code == 204
        assert client.get(avatar, headers=_bearer(administrator)).json() == {"version": None}


def test_the_rule_refuses_other_types_and_large_pictures(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        svg = b"<svg xmlns='http://www.w3.org/2000/svg'/>"
        # The declared type does not count; the first bytes do.
        refused = client.put(
            OWN, headers=_bearer(token) | {"Content-Type": "image/png"}, content=svg
        )
        _assert_problem(refused, status=422, code="invalid_value")
        too_large = PNG + b"\x00" * (PICTURE_MAXIMUM_BYTES - len(PNG) + 1)
        _assert_problem(
            client.put(OWN, headers=_bearer(token), content=too_large),
            status=413,
            code="content_limit_exceeded",
        )
        avatar = f"/api/accounts/users/{_user_id(client, token)}/avatar"
        assert client.get(avatar, headers=_bearer(token)).json() == {"version": None}


def test_pictures_need_a_session_and_a_cookie_upload_needs_its_csrf_token(
    tmp_path: Path,
) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        avatar = f"/api/accounts/users/{_user_id(client, token)}/avatar"
        assert client.get(avatar).status_code == 401
        assert client.get(f"{avatar}/picture").status_code == 401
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
        _assert_problem(client.put(OWN, content=PNG), status=403, code="csrf_token_invalid")
        _assert_problem(client.delete(OWN), status=403, code="csrf_token_invalid")
