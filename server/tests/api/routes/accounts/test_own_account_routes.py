"""A person renames their own account (F82: "Name: edit in place"; issue #338): every reader of
the name answers the new one at once; the name follows the sign-up rules, from their one owner;
only the signed-in person renames, and a cookie session needs its CSRF token. Fictional people."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import TokenScope
from dmw.accounts.domain.values import DISPLAY_NAME_MAXIMUM_LENGTH
from dmw.api.resources import ApplicationResources
from dmw.api.threads_ports import THREAD_AGENT_SESSION_SCOPE
from dmw.kernel.ids import ProjectId, ThreadId, UserId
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
GATEWAY_TOKEN: Final = "fictional-gateway-token"  # noqa: S105 - fictional
COMPANION_APP: Final = f"""
[accounts.companion_identity]
engine_admin_url = "http://engine.invalid"
issuer = "https://auth.example.invalid"
revocation_retry_seconds = 1

[[accounts.companion_identity.apps]]
app_id = "fictional_app"
client_id = "fictional-app"
scopes = ["openid"]
roles = []
service_token_sha256 = "{hashlib.sha256(GATEWAY_TOKEN.encode()).hexdigest()}"
"""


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


def test_neither_an_agents_token_nor_a_companion_apps_token_renames_the_person(
    tmp_path: Path,
) -> None:
    """The threat for this route: an agent, or a companion app's save gateway, renaming the
    person it acts for. Neither credential is a session of that person."""
    with _open_client(tmp_path, COMPANION_APP) as client:
        administrator, member = _signed_in_member(client)
        agent = agent_token(client, member)

        for token in (agent, GATEWAY_TOKEN):
            refused = client.put(PATH, headers=_bearer(token), json={"display_name": "Chosen"})
            assert refused.status_code == 401, refused.text
            assert refused.json()["code"] == "authentication_required"
        assert _names(client, administrator)[MEMBER_EMAIL] == "Bo Member"


def agent_token(client: TestClient, member: str) -> str:
    """A real scoped token of a Run's agent session, for the person of bearer `member`."""
    current = client.get("/api/accounts/sessions/current", headers=_bearer(member))
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    issued = client.portal.call(
        partial(
            resources.accounts.scoped_tokens.issue,
            user_id=UserId.parse(current.json()["user"]["id"]),
            project_id=ProjectId.generate(),
            scope=TokenScope(
                kind=THREAD_AGENT_SESSION_SCOPE, attributes={"thread_id": str(ThreadId.generate())}
            ),
            lifetime=timedelta(hours=1),
        )
    )
    return issued.token.value
