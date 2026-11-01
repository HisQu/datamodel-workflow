"""The sandbox seed makes its two fictional people through the app's own account routes, so every
body it sends must be one those routes accept. GS-7 (2bf4dbbb4) took `membership` out of
InvitationBody while the seed still sent it, and every `rg-texts` seed failed with 422 (verification
lead, 1 Nov): no test held the caller to the contract."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

from dmw.api.routes.accounts.requests import (
    FirstAdministratorSetupBody,
    InvitationAcceptanceBody,
    InvitationBody,
    RequestBody,
)

if TYPE_CHECKING:
    from types import ModuleType

    import pytest

accounts: ModuleType = importlib.import_module("sandbox_runner.accounts")

# The route each body goes to, and the model that route validates it with.
ROUTE_BODIES: dict[str, type[RequestBody]] = {
    "/accounts/first-administrator": FirstAdministratorSetupBody,
    "/accounts/invitations": InvitationBody,
    "/accounts/invitations/acceptance": InvitationAcceptanceBody,
}


def test_the_sandbox_seed_sends_only_bodies_its_account_routes_accept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[tuple[str, object]] = []

    def answer(_origin: str, _method: str, path: str, body: object, *_token: str) -> object:
        sent.append((path, body))
        if path == "/accounts/invitations":
            return {"acceptance_token": "fictional-acceptance"}
        if path == "/accounts/invitations/acceptance":
            return {"user": {"id": "fictional-user", "state": "active"}}
        return {}

    monkeypatch.setattr(accounts, "api", answer)
    monkeypatch.setattr(accounts, "session_token", lambda _origin, _account: "fictional-session")

    accounts.create("http://sandbox.invalid", "fictional-setup-token")

    checked = [path for path, _ in sent if path in ROUTE_BODIES]
    assert checked == list(ROUTE_BODIES)
    for path, body in sent:
        if path in ROUTE_BODIES:
            ROUTE_BODIES[path].model_validate(body)
