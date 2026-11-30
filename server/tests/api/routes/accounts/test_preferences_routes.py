"""HTTP view settings of the signed-in user: own only, typed, CSRF-guarded. Fictional data."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.routes.accounts.dependencies import CSRF_TOKEN_HEADER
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
    from httpx2 import Response

pytestmark = pytest.mark.mongo_integration

PATH = "/api/accounts/users/me/preferences"


DEFAULTS = {
    "workflow_graph_density": "standard",
    "workflow_graph_layout": "horizontal",
    "personal_memory_policy": "off",
    "open_help_in_new_tab": True,
    "open_content_in_new_tab": True,
    "auto_settle_after": "off",
    "favourite_workflows": [],
    "starred_llms": [],
    "reasoning_levels": [],
    # The configuration's (`[accounts.reasoning_levels]`), read by everyone.
    "installation_reasoning_levels": [
        {"agent_id": "claude-code", "effort_id": "high"},
        {"agent_id": "codex", "effort_id": "xhigh"},
    ],
}


def _settings(response: Response) -> dict[str, object]:
    """The settings an answer gives, without the account it names."""
    body: dict[str, object] = response.json()
    return {name: value for name, value in body.items() if name != "user_id"}


def _session_user_id(client: TestClient, headers: dict[str, str] | None = None) -> str:
    current = client.get("/api/accounts/sessions/current", headers=headers or {})
    assert current.status_code == 200, current.text
    user_id: str = current.json()["user"]["id"]
    return user_id


def test_each_user_reads_and_changes_only_their_own_settings(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        administrator = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        assert _accept(client, _invite(client, administrator, MEMBER_EMAIL)).status_code == 201
        verify_and_approve(client, MEMBER_EMAIL, _bearer(administrator))
        member = _log_in_with_bearer(client, MEMBER_EMAIL)

        assert _settings(client.get(PATH, headers=_bearer(member))) == DEFAULTS
        changed = client.patch(
            PATH,
            headers=_bearer(member),
            json={"workflow_graph_density": "compact", "workflow_graph_layout": "vertical"},
        )
        assert changed.status_code == 200, changed.text
        assert _settings(changed) == {
            **DEFAULTS,
            "workflow_graph_density": "compact",
            "workflow_graph_layout": "vertical",
        }
        assert client.get(PATH, headers=_bearer(member)).json() == changed.json()
        assert _settings(client.get(PATH, headers=_bearer(administrator))) == DEFAULTS
        # A setting left out stays as it is.
        assert client.patch(PATH, headers=_bearer(member), json={}).json() == changed.json()
        # Their agents' personal memories wait for them (ADR-0031 D5).
        waiting = client.patch(
            PATH, headers=_bearer(member), json={"personal_memory_policy": "confirm"}
        )
        assert waiting.json()["personal_memory_policy"] == "confirm"
        assert waiting.json()["workflow_graph_density"] == "compact"
        help_in_place = client.patch(
            PATH, headers=_bearer(member), json={"open_help_in_new_tab": False}
        )
        assert help_in_place.json()["open_help_in_new_tab"] is False
        assert help_in_place.json()["workflow_graph_layout"] == "vertical"
        # Johannes, 5 Nov 17:51: content has its own account setting; Help stays as chosen.
        content_in_place = client.patch(
            PATH, headers=_bearer(member), json={"open_content_in_new_tab": False}
        )
        assert content_in_place.status_code == 200, content_in_place.text
        assert content_in_place.json()["open_content_in_new_tab"] is False
        assert content_in_place.json()["open_help_in_new_tab"] is False
        assert client.get(PATH, headers=_bearer(member)).json() == content_in_place.json()
        assert _settings(client.get(PATH, headers=_bearer(administrator))) == DEFAULTS
        # Their own reasoning level for one agent, over the installation's.
        level = {"agent_id": "codex", "effort_id": "high"}
        leveled = client.patch(PATH, headers=_bearer(member), json={"reasoning_level": level})
        assert leveled.json()["reasoning_levels"] == [level]
        cleared = client.patch(
            PATH,
            headers=_bearer(member),
            json={"reasoning_level": {"agent_id": "codex", "effort_id": None}},
        )
        assert cleared.json()["reasoning_levels"] == []
        # Only an agent's ID names a level: it is stored by it (Sol r1 B1).
        not_an_agent = {"agent_id": "$set", "effort_id": "high"}
        refused = client.patch(
            PATH, headers=_bearer(member), json={"reasoning_level": not_an_agent}
        )
        assert refused.status_code == 422, refused.text


def test_starred_llms_are_kept_by_route_and_model_one_star_at_a_time(tmp_path: Path) -> None:
    """Spec: F106, Design C: stars are a personal setting keyed by the LLM on its route,
    an agent or a provider, never by PC; a star or unstar changes that one star (BA16-04)."""
    codex = {"route_kind": "agent", "route": "codex", "model_id": "fictional-model"}
    provider = {"route_kind": "api_key", "route": "api.example.invalid", "model_id": "large"}
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)

        for llm in (codex, provider):
            starred = client.patch(
                PATH, headers=_bearer(token), json={"starred_llm": {"llm": llm, "starred": True}}
            )
            assert starred.status_code == 200, starred.text
        assert starred.json()["starred_llms"] == [codex, provider]
        # Another setting leaves the stars as they are.
        kept = client.patch(PATH, headers=_bearer(token), json={"open_help_in_new_tab": False})
        assert kept.json()["starred_llms"] == [codex, provider]
        unstarred = client.patch(
            PATH, headers=_bearer(token), json={"starred_llm": {"llm": codex, "starred": False}}
        )
        assert client.get(PATH, headers=_bearer(token)).json() == unstarred.json()
        assert unstarred.json()["starred_llms"] == [provider]
        no_pc_key = client.patch(
            PATH,
            headers=_bearer(token),
            json={"starred_llm": {"llm": {**codex, "connector_id": "pc"}, "starred": True}},
        )
        assert no_pc_key.status_code == 422


def test_unknown_settings_and_values_are_refused(tmp_path: Path) -> None:
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        token = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        unknown_value = client.patch(
            PATH, headers=_bearer(token), json={"workflow_graph_density": "tiny"}
        )
        assert unknown_value.status_code == 422
        unknown_setting = client.patch(PATH, headers=_bearer(token), json={"theme": "dark"})
        assert unknown_setting.status_code == 422
        assert _settings(client.get(PATH, headers=_bearer(token))) == DEFAULTS


def test_settings_need_a_session_and_a_cookie_change_needs_its_csrf_token(tmp_path: Path) -> None:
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
        assert client.get(PATH).status_code == 200
        refused = client.patch(PATH, json={"workflow_graph_density": "detailed"})
        assert refused.json()["code"] == "csrf_token_invalid"


def test_settings_name_the_account_of_the_session_that_read_them(tmp_path: Path) -> None:
    """Spec: a tab that knows one account can tell when another tab's sign-in replaced the
    shared session cookie: every answer names the account it belongs to, the session's own."""
    with _open_client(tmp_path) as client:
        _set_up_administrator(client)
        administrator = _log_in_with_bearer(client, ADMINISTRATOR_EMAIL)
        assert _accept(client, _invite(client, administrator, MEMBER_EMAIL)).status_code == 201
        verify_and_approve(client, MEMBER_EMAIL, _bearer(administrator))

        def sign_in_with_cookie(email: str) -> str:
            login = client.post(
                "/api/accounts/sessions",
                json={"email": email, "password": PASSWORD.plaintext, "transport": "cookie"},
            )
            assert login.status_code == 201, login.text
            csrf_token: str = login.json()["csrf_token"]
            return csrf_token

        sign_in_with_cookie(ADMINISTRATOR_EMAIL)
        administrator_id = _session_user_id(client)
        assert client.get(PATH).json()["user_id"] == administrator_id
        # Another tab signs in as the member: the browser's one cookie now holds that session.
        member_csrf_token = sign_in_with_cookie(MEMBER_EMAIL)
        member_id = _session_user_id(client)
        assert member_id != administrator_id
        assert client.get(PATH).json()["user_id"] == member_id
        changed = client.patch(
            PATH,
            headers={CSRF_TOKEN_HEADER: member_csrf_token},
            json={"workflow_graph_layout": "vertical"},
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["user_id"] == member_id
