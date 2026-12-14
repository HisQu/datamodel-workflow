"""A project's rules and the installation's settings over HTTP (accounts.md ST-1):
every member reads the rules, a project administrator replaces them with a reason, only
administrators read and change the installation's settings, and a library's list of
pinning projects refuses a pin from any other project (JD-2). Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader

if TYPE_CHECKING:
    from pathlib import Path

    import httpx2 as httpx

pytestmark = pytest.mark.mongo_integration


def test_rules_and_installation_settings_change_with_a_reason(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            _change_settings(client)
    finally:
        release_test_database(settings)


def _change_settings(client: TestClient) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    rules_path = f"/api/projects/{project_id}/settings"

    read = client.get(rules_path, headers=reader)
    assert read.status_code == 200, read.text
    body = read.json()
    rules = body["rules"]
    # ADR-0028 amendment of 14 Dec: members merge their own tools alone by default.
    assert rules["merge_rules"]["executable"] == {
        "contributor": "allowed",
        "project_administrator": "allowed",
    }
    assert body["last_changes"]["merge_rules"]["reason"] == ""
    assert body["installation"]["new_projects"] == rules
    assert {"corpus", "knowledge_data", "ontology_module"} <= set(body["curatable_item_kinds"])

    stricter = {
        **rules,
        "merge_rules": {
            **rules["merge_rules"],
            "executable": {"contributor": "never", "project_administrator": "never"},
        },
    }
    change = {"rules": stricter, "reason": "Every tool gets a second look."}
    _assert_problem(client.put(rules_path, headers=reader, json=change), 403, "permission_denied")
    incomplete = {**rules, "merge_rules": {"editorial": rules["merge_rules"]["editorial"]}}
    rejected = client.put(
        rules_path, headers=administrator, json={"rules": incomplete, "reason": "Fewer."}
    )
    assert rejected.status_code == 422, rejected.text

    changed = client.put(rules_path, headers=administrator, json=change)
    assert changed.status_code == 200, changed.text
    last = changed.json()["last_changes"]["merge_rules"]
    assert (last["actor"]["user_id"], last["reason"]) == (
        administrator_id,
        "Every tool gets a second look.",
    )
    history = client.get(f"/api/projects/{project_id}/permission-history", headers=administrator)
    newest = history.json()[-1]
    assert (newest["change"], newest["user"], newest["changed_rules"]) == (
        "project_settings_changed",
        None,
        ["merge_rules"],
    )

    installation_path = "/api/accounts/installation-settings"
    _assert_problem(client.get(installation_path, headers=reader), 403, "permission_denied")
    [first_start] = client.get(installation_path, headers=administrator).json()
    assert first_start["actor"] is None
    uncurated = {**first_start["settings"], "creator_curates": False}
    records = client.put(
        installation_path,
        headers=administrator,
        json={"settings": uncurated, "reason": "Curators are chosen by the office."},
    )
    assert records.status_code == 200, records.text
    assert records.json()[-1]["changed"] == ["creator_curates"]
    # Who creates projects is Everyone's "Create projects" (GS-10), set on the group.
    groups = client.get("/api/accounts/groups", headers=administrator).json()["groups"]
    (everyone,) = (group["group_id"] for group in groups if group["system"] == "everyone")
    closed = client.put(
        f"/api/accounts/groups/{everyone}/grants",
        headers=administrator,
        json={"grants": [], "reason": None},
    )
    assert closed.status_code == 204, closed.text
    refused = client.post("/api/projects", headers=reader, json={"name": "Fictional ledger"})
    _assert_problem(refused, 403, "project_creation_not_allowed")


def test_a_library_admits_pins_only_from_the_projects_it_lists(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            _pin_library(client)
    finally:
        release_test_database(settings)


def _pin_library(client: TestClient) -> None:
    library_id, administrator, _administrator_id, reader = _project_with_reader(client)
    charters, letters = (
        client.post("/api/projects", json={"name": name}, headers=administrator).json()["id"]
        for name in ("Fictional charters", "Fictional letters")
    )
    opened = client.post(f"/api/projects/{library_id}/content", headers=administrator)
    version = opened.json()["latest_version"]
    rules_path = f"/api/projects/{library_id}/settings"
    rules = client.get(rules_path, headers=reader).json()["rules"]
    assert rules["pinning_projects"] is None

    listed = {"rules": {**rules, "pinning_projects": [charters]}, "reason": "Only the charters."}
    _assert_problem(client.put(rules_path, headers=reader, json=listed), 403, "permission_denied")
    changed = client.put(rules_path, headers=administrator, json=listed)
    assert changed.status_code == 200, changed.text
    assert changed.json()["rules"]["pinning_projects"] == [charters]

    def propose(project_id: str) -> httpx.Response:
        bindings = {
            "kind": "artifact",
            "name": "Fictional bindings",
            "description": "Pins the fictional library.",
            "media_type": "application/json",
            "schema": "dmw-bindings/1",
            "derived_from": [],
            "content": {"module": "project", "libraries": {library_id: version}, "roles": {}},
        }
        return client.post(
            f"/api/projects/{project_id}/content/change-sets",
            headers=administrator,
            json={
                "title": "Pin the library",
                "edits": [{"operation": "create", "content": bindings}],
            },
        )

    refused = propose(letters)
    _assert_problem(refused, 403, "permission_denied")
    assert refused.json()["details"]["rule"] == "pinning_projects"
    # Admitted, so content checks the pin next: this fictional project is no library yet.
    _assert_problem(propose(charters), 422, "definition_invalid")
