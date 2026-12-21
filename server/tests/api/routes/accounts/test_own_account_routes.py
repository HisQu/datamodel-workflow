"""A person renames their own account (F82: "Name: edit in place"; issue #338): every reader of
the name answers the new one at once; the name follows the sign-up rules, from their one owner;
only the signed-in person renames, and a cookie session needs its CSRF token. Fictional people."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts.domain.values import DISPLAY_NAME_MAXIMUM_LENGTH
from tests.accounts.support import PASSWORD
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

PATH = "/api/accounts/users/me/display-name"


def _signed_in_member(client: TestClient) -> tuple[str, str]:
    """An administrator's and a member's bearer tokens; the member is "Bo Member"."""
    _set_up_administrator(client)
    administrator = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
    accepted = _accept(client, _invite(client, administrator, MEMBER_EMAIL))
    assert accepted.status_code == 201, accepted.text
    return administrator, _log_in_with_bearer(client, MEMBER_EMAIL)


def _names(client: TestClient, administrator: str) -> dict[str, str]:
    listed = client.get("/api/accounts/users", headers=_bearer(administrator))
    assert listed.status_code == 200, listed.text
    return {user["email"]: user["display_name"] for user in listed.json()}


def test_a_person_renames_their_own_account_and_every_reader_answers_the_new_name(
    tmp_path: Path,
) -> None:
    with _open_client(tmp_path) as client:
        administrator, member = _signed_in_member(client)

        renamed = client.put(PATH, headers=_bearer(member), json={"display_name": "  Bo Renamed "})

        assert renamed.status_code == 200, renamed.text
        assert renamed.json()["display_name"] == "Bo Renamed", "trimmed, as at sign-up"
        current = client.get("/api/accounts/sessions/current", headers=_bearer(member))
        assert current.json()["user"]["display_name"] == "Bo Renamed"
        assert _names(client, administrator)[MEMBER_EMAIL] == "Bo Renamed"
        assert _names(client, administrator)[ADMINISTRATOR_EMAIL] != "Bo Renamed"


@pytest.mark.parametrize("name", ["   ", "x" * (DISPLAY_NAME_MAXIMUM_LENGTH + 1)])
def test_a_name_the_sign_up_refuses_is_refused_and_nothing_changes(
    tmp_path: Path, name: str
) -> None:
    with _open_client(tmp_path) as client:
        administrator, member = _signed_in_member(client)

        refused = client.put(PATH, headers=_bearer(member), json={"display_name": name})

        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_value"
        assert _names(client, administrator)[MEMBER_EMAIL] == "Bo Member"


def test_renaming_needs_a_session_and_a_cookie_session_its_csrf_token(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        administrator, _ = _signed_in_member(client)
        nobody = client.put(PATH, json={"display_name": "Someone Else"})
        login = client.post(
            "/api/accounts/sessions",
            json={"email": MEMBER_EMAIL, "password": PASSWORD.plaintext, "transport": "cookie"},
        )
        assert login.status_code == 201, login.text
        act_as_tab_of(client, login)

        without_token = client.put(PATH, json={"display_name": "Someone Else"})

        assert nobody.status_code == 401, nobody.text
        assert without_token.json()["code"] == "csrf_token_invalid"
        assert _names(client, administrator)[MEMBER_EMAIL] == "Bo Member"
