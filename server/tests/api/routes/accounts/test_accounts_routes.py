"""Accounts over HTTP: problem shapes for 401, 403 and 409, cookie and bearer sessions."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.api.problem_responses import PROBLEM_JSON_MEDIA_TYPE
from dmw.api.request_ids import REQUEST_ID_HEADER
from dmw.api.routes.accounts.dependencies import CSRF_TOKEN_HEADER
from tests.accounts.support import (
    PASSWORD,
    PROJECT_CREATION_OFF,
    SETUP_TOKEN,
    accounts_test_settings,
)
from tests.api.account_signup import verify_and_approve
from tests.api.browser_tab import act_as_tab_of
from tests.api.project_groups import join_project_group, project_group_id
from tests.mongo_databases import leased_database
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2 as httpx

pytestmark = pytest.mark.mongo_integration

PLAIN_HTTP_COOKIES = """
[accounts.session_cookie]
name = "dmw_session"
secure = false
same_site = "strict"
"""
"""The test client speaks plain HTTP, which never carries a Secure cookie."""

ADMINISTRATOR_EMAIL = "ada.admin@example.org"
MEMBER_EMAIL = "bo@example.org"


@contextmanager
def _open_client(
    tmp_path: Path, extra_configuration: str = "", *, cookie_name: str = "dmw_session"
) -> Iterator[TestClient]:
    with leased_database() as database_name:
        settings = accounts_test_settings(
            tmp_path,
            database_name=database_name,
            extra_configuration=PLAIN_HTTP_COOKIES.replace("dmw_session", cookie_name)
            + extra_configuration,
        )
        with TestClient(create_app(settings)) as client:
            yield client


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with _open_client(tmp_path) as client:
        yield client


def _assert_problem(response: httpx.Response, *, status: int, code: str) -> dict[str, object]:
    assert response.status_code == status
    assert response.headers["content-type"] == PROBLEM_JSON_MEDIA_TYPE
    body: dict[str, object] = response.json()
    assert body["code"] == code
    assert body["type"] == f"urn:dmw:error:{code}"
    assert body["request_id"] == response.headers[REQUEST_ID_HEADER]
    return body


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _set_up_administrator(client: TestClient) -> None:
    response = client.post(
        "/api/accounts/first-administrator",
        json={
            "setup_token": SETUP_TOKEN,
            "email": ADMINISTRATOR_EMAIL,
            "password": PASSWORD.plaintext,
            "display_name": "Ada Admin",
        },
    )
    assert response.status_code == 201, response.text


def _log_in_with_bearer(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/accounts/sessions",
        json={"email": email, "password": PASSWORD.plaintext, "transport": "bearer"},
    )
    assert response.status_code == 201, response.text
    token: str = response.json()["session_token"]
    return token


def _invite(client: TestClient, administrator_token: str, email: str) -> str:
    response = client.post(
        "/api/accounts/invitations",
        headers=_bearer(administrator_token),
        json={"email": email, "account_role": "member"},
    )
    assert response.status_code == 201, response.text
    acceptance_token: str = response.json()["acceptance_token"]
    return acceptance_token


def _accept(client: TestClient, acceptance_token: str) -> httpx.Response:
    return client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": acceptance_token,
            "password": PASSWORD.plaintext,
            "display_name": "Bo Member",
        },
    )


def test_request_without_session_is_401_problem(client: TestClient) -> None:
    for headers in ({}, {"Authorization": "Basic ZmljdGlvbmFs"}, _bearer("dmws_unknown")):
        _assert_problem(
            client.get("/api/projects", headers=headers), status=401, code="authentication_required"
        )


def _log_in_new_member(client: TestClient) -> str:
    _set_up_administrator(client)
    administrator_token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
    assert _accept(client, _invite(client, administrator_token, MEMBER_EMAIL)).is_success
    verify_and_approve(client, MEMBER_EMAIL, _bearer(administrator_token))
    return _log_in_with_bearer(client, MEMBER_EMAIL)


def _installation_actions(client: TestClient, token: str) -> list[str]:
    current = client.get("/api/accounts/sessions/current", headers=_bearer(token))
    assert current.status_code == 200
    actions: list[str] = current.json()["permitted_actions"]
    return actions


def test_a_member_session_offers_project_creation_and_creates_a_project(
    client: TestClient,
) -> None:
    member_token = _log_in_new_member(client)

    assert _installation_actions(client, member_token) == ["create_project", "report_problem"]
    response = client.post(
        "/api/projects", headers=_bearer(member_token), json={"name": "Fictional notebook"}
    )
    assert response.status_code == 201, response.text


def test_the_session_says_whether_the_project_list_holds_every_project(
    client: TestClient,
) -> None:
    """The web words an empty project list from this, not from the account role (M3-1)."""
    member_token = _log_in_new_member(client)
    administrator_token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
    for token, name in ((member_token, "Fictional notebook"), (administrator_token, "Ledger")):
        created = client.post("/api/projects", headers=_bearer(token), json={"name": name})
        assert created.status_code == 201, created.text

    def complete(token: str) -> bool:
        current = client.get("/api/accounts/sessions/current", headers=_bearer(token))
        flag: bool = current.json()["lists_every_project"]
        return flag

    def listed(token: str) -> set[str]:
        return {each["name"] for each in client.get("/api/projects", headers=_bearer(token)).json()}

    assert complete(administrator_token)
    assert {"Fictional notebook", "Ledger"} <= listed(administrator_token)
    assert not complete(member_token)
    assert "Ledger" not in listed(member_token)


def test_member_creating_a_project_where_it_is_off_is_403_problem(tmp_path: Path) -> None:
    with _open_client(tmp_path, PROJECT_CREATION_OFF) as client:
        member_token = _log_in_new_member(client)

        # Every signed-in person may report a problem (F13, W-08); only project creation is off.
        assert _installation_actions(client, member_token) == ["report_problem"]
        response = client.post(
            "/api/projects", headers=_bearer(member_token), json={"name": "Fictional notebook"}
        )

    body = _assert_problem(response, status=403, code="project_creation_not_allowed")
    # The one refusal shape (GS-8): what is missing, about whom, and what would open it.
    details = body["details"]
    assert at(details, "action") == "create_project"
    assert at(details, "refusal") == "missing_permission"
    assert at(details, "concern") == "viewer"
    assert at(details, "remedy", "needs") == "create_projects"
    assert at(details, "remedy", "deciders") == [], "an installation permission names nobody"


def test_accepting_an_invitation_twice_is_409_problem(client: TestClient) -> None:
    _set_up_administrator(client)
    acceptance_token = _invite(
        client, _log_in_with_bearer(client, ADMINISTRATOR_EMAIL), MEMBER_EMAIL
    )
    assert _accept(client, acceptance_token).status_code == 201

    body = _assert_problem(
        _accept(client, acceptance_token), status=409, code="illegal_state_transition"
    )

    details = body["details"]
    assert isinstance(details, dict)
    assert (details["state_machine"], details["state"]) == ("invitation", "accepted")
    assert acceptance_token not in str(body)


def test_wrong_password_is_401_without_saying_which_part_is_wrong(client: TestClient) -> None:
    _set_up_administrator(client)

    response = client.post(
        "/api/accounts/sessions",
        json={"email": ADMINISTRATOR_EMAIL, "password": "fictional wrong", "transport": "bearer"},
    )

    _assert_problem(response, status=401, code="invalid_credentials")
    assert "fictional wrong" not in response.text


def test_cookie_session_needs_its_csrf_token_on_unsafe_requests(client: TestClient) -> None:
    _set_up_administrator(client)
    login = client.post(
        "/api/accounts/sessions",
        json={"email": ADMINISTRATOR_EMAIL, "password": PASSWORD.plaintext, "transport": "cookie"},
    )
    assert login.status_code == 201
    act_as_tab_of(client, login)
    body = login.json()
    assert body["session_token"] is None, "a cookie session's token stays in the cookie"
    set_cookie = login.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=strict" in set_cookie
    csrf_token = body["session"]["csrf_token"]

    current = client.get("/api/accounts/sessions/current")
    assert current.status_code == 200
    assert current.json()["csrf_token"] == csrf_token

    without_header = client.post("/api/projects", json={"name": "Fictional project"})
    _assert_problem(without_header, status=403, code="csrf_token_invalid")
    wrong_header = client.post(
        "/api/projects", headers={CSRF_TOKEN_HEADER: "0" * 64}, json={"name": "Fictional project"}
    )
    _assert_problem(wrong_header, status=403, code="csrf_token_invalid")
    with_header = client.post(
        "/api/projects", headers={CSRF_TOKEN_HEADER: csrf_token}, json={"name": "Fictional project"}
    )
    assert with_header.status_code == 201

    logout = client.delete(
        "/api/accounts/sessions/current", headers={CSRF_TOKEN_HEADER: csrf_token}
    )
    assert logout.status_code == 204
    _assert_problem(
        client.get("/api/accounts/sessions/current"), status=401, code="authentication_required"
    )


def test_bearer_session_reads_its_project_and_permitted_actions(client: TestClient) -> None:
    _set_up_administrator(client)
    token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
    created = client.post("/api/projects", headers=_bearer(token), json={"name": "Fictional atlas"})
    assert created.status_code == 201
    assert "set-cookie" not in created.headers

    overview = client.get(f"/api/projects/{created.json()['id']}", headers=_bearer(token))

    assert overview.status_code == 200
    assert "manage_curators" in overview.json()["permitted_actions"]
    _assert_problem(
        client.get("/api/projects/not-a-uuid", headers=_bearer(token)),
        status=400,
        code="invalid_identifier",
    )


def test_two_cookie_names_isolate_login_read_and_logout(tmp_path: Path) -> None:
    first_directory = tmp_path / "first"
    second_directory = tmp_path / "second"
    first_directory.mkdir()
    second_directory.mkdir()
    with (
        _open_client(first_directory, cookie_name="dmw_session_a") as first,
        _open_client(second_directory, cookie_name="dmw_session_b") as second,
    ):
        csrf_tokens = []
        for client, name in ((first, "dmw_session_a"), (second, "dmw_session_b")):
            _set_up_administrator(client)
            login = client.post(
                "/api/accounts/sessions",
                json={
                    "email": ADMINISTRATOR_EMAIL,
                    "password": PASSWORD.plaintext,
                    "transport": "cookie",
                },
            )
            assert login.status_code == 201
            assert set(login.cookies) == {name}
            act_as_tab_of(client, login)
            csrf_tokens.append(login.json()["session"]["csrf_token"])

        # A browser sends both cookies to either port on the same host.
        first.cookies.update(second.cookies)
        second.cookies.update(first.cookies)
        for client, csrf_token in zip((first, second), csrf_tokens, strict=True):
            current = client.get("/api/accounts/sessions/current")
            assert current.status_code == 200
            assert current.json()["csrf_token"] == csrf_token

        logout = first.delete(
            "/api/accounts/sessions/current", headers={CSRF_TOKEN_HEADER: csrf_tokens[0]}
        )
        assert logout.status_code == 204
        # The ended session's cookie stays, and no longer signs anyone in.
        assert "set-cookie" not in logout.headers
        assert first.get("/api/accounts/sessions/current").status_code == 401
        second.cookies = first.cookies
        assert second.get("/api/accounts/sessions/current").status_code == 200


def test_member_suggestions_carry_a_name_and_a_masked_email_for_member_managers_only(
    client: TestClient,
) -> None:
    member_token = _log_in_new_member(client)
    administrator = _bearer(_log_in_with_bearer(client, ADMINISTRATOR_EMAIL))
    created = client.post("/api/projects", headers=administrator, json={"name": "Fictional maps"})
    project_id = created.json()["id"]
    readers = project_group_id(client, administrator, project_id, SystemGroup.READERS)
    path = f"/api/accounts/groups/{readers}/member-suggestions"

    suggested = client.post(path, headers=administrator, json={"query": "bo member"})

    assert suggested.status_code == 200, suggested.text
    assert suggested.json() == [
        {
            "user_id": suggested.json()[0]["user_id"],
            "display_name": "Bo Member",
            "email_hint": "b…@example.org",
        }
    ]
    _assert_problem(
        client.post(path, headers=_bearer(member_token), json={"query": "ada"}),
        status=403,
        code="permission_denied",
    )
    project = f"/api/projects/{project_id}"
    assert client.get(project, headers=_bearer(member_token)).status_code == 403
    join_project_group(
        client, administrator, project_id, SystemGroup.READERS, suggested.json()[0]["user_id"]
    )
    assert client.get(project, headers=_bearer(member_token)).status_code == 200
