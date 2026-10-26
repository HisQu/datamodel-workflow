"""A project's rules over HTTP (accounts.md PS-1): every member reads them, a project
administrator changes one with a reason, and the change shows in the permission history.
Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.content.mongo_support import (
    SIGNUP_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration

FOUR_EYES = "executable_items_require_second_reviewer"


def test_a_project_administrator_changes_a_rule_with_a_reason(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path, database_prefix=SIGNUP_TEST_DATABASE_PREFIX)
    try:
        with TestClient(application.create_app(settings)) as client:
            _change_a_rule(client)
    finally:
        drop_test_database(settings)


def _change_a_rule(client: TestClient) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    rules = f"/api/projects/{project_id}/settings"

    read = client.get(rules, headers=reader)
    assert read.status_code == 200, read.text
    assert read.json()["rules"] == [
        {
            "name": FOUR_EYES,
            "value": "when_shared",
            "installation_default": "when_shared",
            "allowed_values": ["always", "when_shared", "never"],
            "last_change": None,
        }
    ]
    assert read.json()["installation"]["creator_curates"] is True

    change = {"value": "always", "reason": "Every tool gets a second look."}
    _assert_problem(
        client.put(f"{rules}/{FOUR_EYES}", headers=reader, json=change), 403, "permission_denied"
    )
    no_reason = client.put(
        f"{rules}/{FOUR_EYES}", headers=administrator, json={"value": "always", "reason": ""}
    )
    assert no_reason.status_code == 422, no_reason.text

    changed = client.put(f"{rules}/{FOUR_EYES}", headers=administrator, json=change)
    assert changed.status_code == 200, changed.text
    [rule] = changed.json()["rules"]
    assert rule["value"] == "always"
    assert rule["last_change"]["actor"]["user_id"] == administrator_id
    assert rule["last_change"]["reason"] == "Every tool gets a second look."

    history = client.get(f"/api/projects/{project_id}/permission-history", headers=administrator)
    last = history.json()[-1]
    assert last["change"] == "project_setting_changed"
    assert last["user"] is None
    assert (last["setting_name"], last["setting_value"], last["reason"]) == (
        FOUR_EYES,
        "always",
        "Every tool gets a second look.",
    )
