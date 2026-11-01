"""The sandbox seed makes its two fictional people and Konrad's project memberships through the app's
own routes, from bare Python outside the server, so nothing else holds it to the API's contract.
Permissions revision 3 broke it twice without a test noticing (verification lead and quality lead
S5, 1 Nov): GS-7 took `membership` out of InvitationBody (422), and the project members route went
(404). Every call the seed makes must name an operation in the generated schema, and every body
must validate against its route's model."""

from __future__ import annotations

import importlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.api.routes.accounts.access.bodies import GroupMemberBody
from dmw.api.routes.accounts.requests import (
    FirstAdministratorSetupBody,
    InvitationAcceptanceBody,
    InvitationBody,
)

if TYPE_CHECKING:
    from types import ModuleType

    import pytest
    from pydantic import BaseModel

accounts: ModuleType = importlib.import_module("sandbox_runner.accounts")

SCHEMA: Final = Path(__file__).resolve().parents[3] / "schema" / "openapi.json"
PROJECT_ID: Final = "fictional-project"
GROUP_ID: Final = "fictional-contributors"

# The routes whose bodies the seed builds, and the model each validates them with.
ROUTE_BODIES: Final[dict[str, type[BaseModel]]] = {
    "/accounts/first-administrator": FirstAdministratorSetupBody,
    "/accounts/invitations": InvitationBody,
    "/accounts/invitations/acceptance": InvitationAcceptanceBody,
    f"/accounts/groups/{GROUP_ID}/members": GroupMemberBody,
}


def _answer(path: str) -> object:
    answers: dict[str, object] = {
        "/accounts/invitations": {"acceptance_token": "fictional-acceptance"},
        "/accounts/invitations/acceptance": {"user": {"id": "konrad", "state": "active"}},
        "/projects": [{"id": PROJECT_ID, "name": "RG"}],
        f"/projects/{PROJECT_ID}/access": {
            "groups": [
                {"group_id": "fictional-readers", "system": "readers", "project_id": PROJECT_ID},
                {"group_id": GROUP_ID, "system": "contributors", "project_id": PROJECT_ID},
            ]
        },
    }
    return answers.get(path, {})


def _operations() -> list[tuple[str, re.Pattern[str]]]:
    paths = json.loads(SCHEMA.read_text(encoding="utf-8"))["paths"]
    return [
        (method.upper(), re.compile("^" + re.sub(r"\{[^/}]+\}", "[^/]+", template) + "$"))
        for template, methods in paths.items()
        for method in methods
    ]


def test_every_call_the_sandbox_seed_makes_is_an_operation_the_app_serves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[tuple[str, str, object]] = []

    def answer(_origin: str, method: str, path: str, body: object, *_token: str) -> object:
        sent.append((method, path, body))
        return _answer(path)

    monkeypatch.setattr(accounts, "api", answer)
    monkeypatch.setattr(accounts, "session_token", lambda _origin, _account: "fictional-session")

    people = accounts.create("http://sandbox.invalid", "fictional-setup-token")
    accounts.add_member("http://sandbox.invalid", people, "RG", "contributors")

    operations = _operations()
    for method, path, _ in sent:
        served = [pattern for verb, pattern in operations if verb == method]
        assert any(pattern.match("/api" + path) for pattern in served), (method, path)
    validated = [path for _, path, _ in sent if path in ROUTE_BODIES]
    assert validated == list(ROUTE_BODIES)
    for _, path, body in sent:
        if path in ROUTE_BODIES:
            ROUTE_BODIES[path].model_validate(body)
