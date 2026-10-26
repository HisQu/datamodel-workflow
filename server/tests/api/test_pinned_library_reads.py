"""What is pinned into a project is visible to its members (JD-2): a reader of a project
opens an item of the library version its `main` pins, without being a member of the
library; the library's drafts stay closed to them. Fictional projects and people only."""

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
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration


def test_a_member_reads_a_pinned_library_item_through_the_project(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path, database_prefix=SIGNUP_TEST_DATABASE_PREFIX)
    try:
        with TestClient(application.create_app(settings)) as client:
            _read_through_the_pin(client)
    finally:
        drop_test_database(settings)


def _bindings(module: str, libraries: dict[str, str]) -> dict[str, JsonValue]:
    return {
        "operation": "create",
        "content": {
            "kind": "artifact",
            "name": "Fictional bindings",
            "description": "Fictional module bindings.",
            "media_type": "application/json",
            "schema": "dmw-bindings/1",
            "derived_from": [],
            "content": {"module": module, "libraries": dict(libraries), "roles": {}},
        },
    }


def _merged(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    curator_id: str,
    edits: list[dict[str, JsonValue]],
) -> dict[str, JsonValue]:
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        json={"title": "Fictional change", "edits": edits},
        headers=headers,
    )
    assert proposed.status_code == 201, proposed.text
    view: dict[str, JsonValue] = proposed.json()
    for kind in {str(item["kind"]) for item in proposed.json()["items"]}:
        assigned = client.post(
            f"/api/projects/{project_id}/curators",
            headers=headers,
            json={"user_id": curator_id, "item_kind": kind, "item_id": None},
        )
        # A project's creator curates every kind already (`creator_curates`).
        assert assigned.status_code in {201, 409}, assigned.text
    change_set = proposed.json()["change_set"]["change_set_id"]
    merged = client.post(
        f"/api/content/change-sets/{change_set}/merge",
        json={"reviewed_head": view["head"], "reason": "Fictional."},
        headers=headers,
    )
    assert merged.status_code == 200, merged.text
    return view


def _read_through_the_pin(client: TestClient) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    created = client.post(
        "/api/projects", json={"name": "Fictional library"}, headers=administrator
    )
    library_id = created.json()["id"]
    prompt: dict[str, JsonValue] = {
        "kind": "prompt",
        "name": "Fictional prompt",
        "text": "Name the fictional places.",
    }
    view = _merged(
        client,
        administrator,
        library_id,
        administrator_id,
        [_bindings("library", {}), {"operation": "create", "content": prompt}],
    )
    [reference] = [at(item, "new") for item in each(view, "items") if at(item, "kind") == "prompt"]
    item_path = f"/api/content/items/{reference}"
    _assert_problem(client.get(item_path, headers=reader), 403, "permission_denied")

    library = client.get(f"/api/projects/{library_id}/content", headers=administrator).json()
    pin = _bindings("project", {library_id: library["latest_version"]})
    _merged(client, administrator, project_id, administrator_id, [pin])

    draft = client.post(
        f"/api/projects/{library_id}/content/change-sets",
        json={
            "title": "Fictional draft",
            "edits": [{"operation": "create", "content": {**prompt, "name": "Fictional draft"}}],
        },
        headers=administrator,
    )
    assert draft.status_code == 201, draft.text
    [unpublished] = [
        at(item, "new") for item in each(draft.json(), "items") if at(item, "kind") == "prompt"
    ]

    read = client.get(item_path, headers=reader)
    assert read.status_code == 200, read.text
    assert client.get(f"{item_path}/file", headers=reader).status_code == 200
    draft_path = f"/api/content/items/{unpublished}"
    _assert_problem(client.get(draft_path, headers=reader), 403, "permission_denied")
    _assert_problem(client.get(f"{draft_path}/file", headers=reader), 403, "permission_denied")
