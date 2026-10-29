"""Deleting a project over HTTP, and the deleted projects administrators restore (F121).
Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_a_deleted_project_is_gone_until_an_administrator_restores_it(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            _delete_and_restore(client)
    finally:
        release_test_database(settings)


def _delete_and_restore(client: TestClient) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    deletion = f"/api/projects/{project_id}/deletion"
    _assert_problem(
        client.post(deletion, headers=reader, json={"typed_name": "Fictional project"}),
        403,
        "permission_denied",
    )
    _assert_problem(
        client.post(deletion, headers=administrator, json={"typed_name": "Fictional"}),
        422,
        "invalid_value",
    )

    deleted = client.post(deletion, headers=administrator, json={"typed_name": "Fictional project"})
    assert deleted.status_code == 200, deleted.text
    assert (deleted.json()["state"], deleted.json()["deleted_by"]["user_id"]) == (
        "deleted",
        administrator_id,
    )
    for person in (administrator, reader):
        assert project_id not in [
            project["id"] for project in client.get("/api/projects", headers=person).json()
        ]
        _assert_problem(
            client.get(f"/api/projects/{project_id}", headers=person), 404, "resource_not_found"
        )
    _assert_problem(client.get("/api/deleted-projects", headers=reader), 403, "permission_denied")
    listed = client.get("/api/deleted-projects", headers=administrator)
    assert [(project["id"], project["purge_available"]) for project in listed.json()] == [
        (project_id, False)
    ], listed.text
    # Threads, content and knowledge data have no purger yet: the purge refuses up front.
    _assert_problem(
        client.post(
            f"/api/deleted-projects/{project_id}/purge",
            headers=administrator,
            json={"typed_name": "Fictional project"},
        ),
        409,
        "project_purge_unavailable",
    )

    restored = client.post(f"/api/deleted-projects/{project_id}/restore", headers=administrator)
    assert restored.status_code == 200, restored.text
    overview = client.get(f"/api/projects/{project_id}", headers=reader)
    assert overview.status_code == 200, overview.text
    history = client.get(f"/api/projects/{project_id}/permission-history", headers=administrator)
    assert [event["change"] for event in history.json()][-2:] == [
        "project_deleted",
        "project_restored",
    ]
