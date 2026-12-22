"""A person changes their own password (F82; #338, PRV-174): only with the current one,
checked and counted as a login is; the change keeps this session, ends every other one and
revokes every connector of the account (security review L-2); no password is echoed or
logged (accounts.md invariant 1). Fictional people and passwords."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.accounts import ConnectorDeviceState, Principal
from dmw.accounts.services.sessions import SessionService
from dmw.api.resources import ApplicationResources
from dmw.kernel.ids import UserId
from dmw.kernel.json_forms import compact_json_text
from tests.accounts.support import PASSWORD
from tests.accounts.test_connectors import _device
from tests.api.browser_tab import act_as_tab_of
from tests.api.routes.accounts.test_accounts_routes import (
    MEMBER_EMAIL,
    _bearer,
    _log_in_with_bearer,
    _open_client,
)
from tests.api.routes.accounts.test_own_account_routes import (
    COMPANION_APP,
    GATEWAY_TOKEN,
    _signed_in_member,
    agent_token,
)

if TYPE_CHECKING:
    from pathlib import Path

    import httpx2 as httpx
    from fastapi.testclient import TestClient

    from dmw.accounts import AccountsModule
    from tests.support import JsonLogCapture

pytestmark = pytest.mark.mongo_integration

PATH = "/api/accounts/users/me/password"
NEW: Final = "a different fictional passphrase"
WRONG: Final = "not the fictional passphrase"


def _change(client: TestClient, token: str | None, current: str, new: str = NEW) -> httpx.Response:
    headers = {} if token is None else _bearer(token)
    body = {"current_password": current, "new_password": new}
    return client.put(PATH, headers=headers, json=body)


def _log_in(client: TestClient, password: str) -> httpx.Response:
    body = {"email": MEMBER_EMAIL, "password": password, "transport": "bearer"}
    return client.post("/api/accounts/sessions", json=body)


def _accounts(client: TestClient) -> AccountsModule:
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    return resources.accounts


def _member_with_a_connector(client: TestClient) -> tuple[str, str, Principal]:
    """The member's acting and other bearer sessions, and the member, with one paired PC."""
    _, acting = _signed_in_member(client)
    other = _log_in_with_bearer(client, MEMBER_EMAIL)
    user = client.get("/api/accounts/sessions/current", headers=_bearer(acting)).json()["user"]
    member = Principal(user_id=UserId.parse(user["id"]), account_role=user["account_role"])
    pairing = _accounts(client).connector_pairing
    assert client.portal is not None
    started = client.portal.call(pairing.start, _device(Ed25519PrivateKey.generate()))
    client.portal.call(partial(pairing.approve, session=None), member, started.user_code)
    return acting, other, member


def _connector_states(client: TestClient, member: Principal) -> list[ConnectorDeviceState]:
    assert client.portal is not None
    listed = client.portal.call(_accounts(client).connector_pairing.list_connectors, member)
    return [connector.state for connector in listed]


async def _failing(*_: object, **__: object) -> int:
    failure = "fictional failure"
    raise RuntimeError(failure)


def _signed_in(client: TestClient, token: str) -> bool:
    return client.get("/api/accounts/sessions/current", headers=_bearer(token)).is_success


def test_a_change_keeps_this_session_and_ends_the_others_and_every_connector(
    tmp_path: Path,
) -> None:
    with _open_client(tmp_path) as client:
        acting, other, member = _member_with_a_connector(client)

        changed = _change(client, acting, PASSWORD.plaintext)

        assert changed.status_code == 204, changed.text
        assert _signed_in(client, acting)
        assert not _signed_in(client, other)
        assert _connector_states(client, member) == [ConnectorDeviceState.REVOKED]
        assert _log_in(client, PASSWORD.plaintext).json()["code"] == "invalid_credentials"
        assert _log_in(client, NEW).status_code == 201


def test_a_wrong_current_password_changes_nothing_and_counts_as_a_failed_sign_in(
    tmp_path: Path,
) -> None:
    """Five failures are free per email; the sixth here locks the sign-in form too."""
    with _open_client(tmp_path) as client:
        acting, other, member = _member_with_a_connector(client)

        refused = [_change(client, acting, WRONG) for _ in range(6)]

        assert {(answer.status_code, answer.json()["code"]) for answer in refused} == {
            (401, "invalid_credentials")
        }
        assert _signed_in(client, acting), "a wrong password is not an ended session"
        assert _signed_in(client, other)
        assert _connector_states(client, member) == [ConnectorDeviceState.ACTIVE]
        assert _log_in(client, PASSWORD.plaintext).json()["code"] == "rate_limited"
        assert _change(client, acting, PASSWORD.plaintext).json()["code"] == "rate_limited"


def test_no_password_is_echoed_or_logged(
    tmp_path: Path, json_logs: JsonLogCapture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In the answers and in the log lines as production writes them, a 500 included: its
    handler logs the exception with its causes."""
    with _open_client(tmp_path) as client:
        _, acting = _signed_in_member(client)

        too_short = _change(client, acting, PASSWORD.plaintext, new="fictional-7")
        malformed = client.put(
            PATH,
            headers=_bearer(acting),
            json={"current_password": PASSWORD.plaintext, "new_password": [NEW], "extra": NEW},
        )
        monkeypatch.setattr(SessionService, "revoke_others_of", _failing)
        failed = _change(client, acting, PASSWORD.plaintext)

        assert too_short.json()["code"] == "invalid_value"
        assert malformed.json()["code"] == "request_validation_failed"
        assert failed.status_code == 500
        assert json_logs.entries_at_level("error"), "the 500 is logged"
        logged = compact_json_text(json_logs.entries())
        for secret in (PASSWORD.plaintext, NEW, "fictional-7"):
            assert secret not in too_short.text + malformed.text + failed.text
            assert secret not in logged


def test_neither_a_cookie_without_csrf_nor_an_agents_or_an_apps_token_changes_it(
    tmp_path: Path,
) -> None:
    with _open_client(tmp_path, COMPANION_APP) as client:
        _, acting = _signed_in_member(client)
        agent = agent_token(client, acting)
        cookie = client.post(
            "/api/accounts/sessions",
            json={"email": MEMBER_EMAIL, "password": PASSWORD.plaintext, "transport": "cookie"},
        )
        act_as_tab_of(client, cookie)

        without_csrf = _change(client, None, PASSWORD.plaintext)
        as_agent = _change(client, agent, PASSWORD.plaintext)
        as_app = _change(client, GATEWAY_TOKEN, PASSWORD.plaintext)

        assert without_csrf.json()["code"] == "csrf_token_invalid"
        assert {as_agent.json()["code"], as_app.json()["code"]} == {"authentication_required"}
        assert _log_in(client, PASSWORD.plaintext).status_code == 201


def test_the_new_password_is_written_before_the_others_are_ended(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Double: ending the other sessions fails. As with a reset, the new password stands and
    the other session lives; changing it again with the new one ends them."""

    with _open_client(tmp_path) as client:
        acting, other, _ = _member_with_a_connector(client)
        with monkeypatch.context() as patched:
            patched.setattr(SessionService, "revoke_others_of", _failing)
            failed = _change(client, acting, PASSWORD.plaintext)

        assert failed.status_code == 500
        assert _signed_in(client, other)
        assert _log_in(client, NEW).status_code == 201
        again = _change(client, acting, NEW, new="a third fictional passphrase")
        assert again.status_code == 204, again.text
        assert not _signed_in(client, other)
        assert _signed_in(client, acting)
