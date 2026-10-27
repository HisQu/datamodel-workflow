"""A new project pins the installation's libraries for new projects, with its own copy of
each starter they name (F16, ADR-0021; built provisionally): its creator need not read the
library, since the administrator who chose it admitted the pins (JD-2). Fictional projects
and people only."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.api.test_pinned_library_reads import _merged
from tests.content.mongo_support import (
    SIGNUP_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

_INSTALLATION_PATH = "/api/accounts/installation-settings"
_LIBRARY_WORKFLOW = "01a17b20-0000-7000-8000-00000000f1c7"
"""A library Workflow a new project runs, by the library's bindings; only its ID is copied."""
_RULES: dict[str, JsonValue] = {
    "kind": "artifact",
    "name": "Fictional rules",
    "description": "How fictional letters split.",
    "media_type": "application/json",
    "schema": "fictional-rules/1",
    "derived_from": [],
    "content": {"split": "paragraphs"},
}


def test_a_new_project_starts_with_the_installation_libraries(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path, database_prefix=SIGNUP_TEST_DATABASE_PREFIX)
    try:
        with TestClient(application.create_app(settings)) as client:
            _start_with_the_library(client)
    finally:
        drop_test_database(settings)


def _start_with_the_library(client: TestClient) -> None:
    _, administrator, administrator_id, member = _project_with_reader(client)
    library_id = client.post(
        "/api/projects", json={"name": "Fictional library"}, headers=administrator
    ).json()["id"]
    created = _merged(
        client,
        administrator,
        library_id,
        administrator_id,
        [{"operation": "create", "content": _RULES}],
    )
    [starter] = [str(at(item, "new")) for item in each(created, "items")]
    starter_id = starter.split("@", 1)[0]
    bindings: dict[str, JsonValue] = {
        "kind": "artifact",
        "name": "Fictional library bindings",
        "description": "Declares the fictional library.",
        "media_type": "application/json",
        "schema": "dmw-bindings/1",
        "derived_from": [],
        "content": {
            "module": "library",
            "starters": {"fictional_rules": starter_id},
            "workflows": [_LIBRARY_WORKFLOW],
        },
    }
    _merged(
        client,
        administrator,
        library_id,
        administrator_id,
        [{"operation": "create", "content": bindings}],
    )

    [record] = client.get(_INSTALLATION_PATH, params={"limit": 1}, headers=administrator).json()
    chosen = client.put(
        _INSTALLATION_PATH,
        headers=administrator,
        json={
            "settings": {**record["settings"], "new_project_libraries": [library_id]},
            "reason": "Every project starts with the fictional library.",
        },
    )
    assert chosen.status_code == 200, chosen.text
    assert chosen.json()[-1]["changed"] == ["new_project_libraries"]

    # A member who cannot read the library creates a project: it pins the library anyway.
    project_id = client.post(
        "/api/projects", json={"name": "Fictional letters"}, headers=member
    ).json()["id"]
    listing = client.get(f"/api/projects/{project_id}/content/items", headers=member)
    assert listing.status_code == 200, listing.text
    items = {str(at(item, "name")): item for item in each(listing.json(), "items")}
    assert set(items) == {"Project bindings", "Fictional rules"}
    copy = _item_file(client, member, items["Fictional rules"])
    assert copy["derived_from"] == [starter]
    assert copy["content"] == _RULES["content"]
    library = client.get(f"/api/projects/{library_id}/content", headers=administrator).json()
    assert _item_file(client, member, items["Project bindings"])["content"] == {
        "libraries": {library_id: library["latest_version"]},
        "roles": {"fictional_rules": at(items["Fictional rules"], "item_id")},
        "workflows": [_LIBRARY_WORKFLOW],
    }

    # A seed brings its own bindings: its project starts empty.
    seeded = client.post(
        "/api/projects",
        json={"name": "Fictional seed", "pin_new_project_libraries": False},
        headers=administrator,
    ).json()["id"]
    _assert_problem(
        client.get(f"/api/projects/{seeded}/content", headers=administrator),
        404,
        "resource_not_found",
    )

    # An older project without content gains them later, the same way, once.
    gain = f"/api/projects/{seeded}/content/new-project-libraries"
    gained = client.post(gain, headers=administrator)
    assert gained.status_code == 200, gained.text
    later = client.get(f"/api/projects/{seeded}/content/items", headers=administrator)
    assert {str(at(item, "name")) for item in each(later.json(), "items")} == {
        "Project bindings",
        "Fictional rules",
    }
    _assert_problem(client.post(gain, headers=administrator), 409, "resource_already_exists")

    # A refused pin writes nothing, so the project can gain the library once it is admitted.
    refused = client.post(
        "/api/projects",
        json={"name": "Fictional ledger", "pin_new_project_libraries": False},
        headers=administrator,
    ).json()["id"]
    library_rules = f"/api/projects/{library_id}/settings"
    rules = client.get(library_rules, headers=administrator).json()["rules"]
    for listed, reason in (([seeded], "Only the seed pins it."), (None, "Everyone may pin it.")):
        changed = client.put(
            library_rules,
            headers=administrator,
            json={"rules": {**rules, "pinning_projects": listed}, "reason": reason},
        )
        assert changed.status_code == 200, changed.text
        if listed is not None:
            gain_refused = f"/api/projects/{refused}/content/new-project-libraries"
            _assert_problem(
                client.post(gain_refused, headers=administrator), 403, "permission_denied"
            )
            _assert_problem(
                client.get(f"/api/projects/{refused}/content", headers=administrator),
                404,
                "resource_not_found",
            )
    # Content opened empty, as for a free Thread, starts like none.
    opened = client.post(f"/api/projects/{refused}/content", headers=administrator)
    assert opened.status_code == 200, opened.text
    retried = client.post(
        f"/api/projects/{refused}/content/new-project-libraries", headers=administrator
    )
    assert retried.status_code == 200, retried.text


def _item_file(client: TestClient, headers: dict[str, str], item: object) -> dict[str, JsonValue]:
    read = client.get(f"/api/content/items/{at(item, 'reference')}/file", headers=headers)
    assert read.status_code == 200, read.text
    content: dict[str, JsonValue] = json.loads(read.content)
    return content
