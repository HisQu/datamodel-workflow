"""Task contract, 3 Nov: administrators rename; live names are taken, deleted names free."""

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


@pytest.mark.parametrize(
    "scenario",
    ["administrator", "reader", "create_taken", "rename_taken", "deleted_name", "deleted_create"],
)
def test_project_names(tmp_path: Path, scenario: str) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, _, reader = _project_with_reader(client)
            rename = f"/api/projects/{project_id}/name"
            if scenario == "reader":
                _assert_problem(
                    client.put(rename, headers=reader, json={"name": "Changed"}),
                    403,
                    "permission_denied",
                )
            elif scenario == "administrator":
                response = client.put(rename, headers=administrator, json={"name": "RG (Bärbel)"})
                assert response.status_code == 200, response.text
                assert response.json()["name"] == "RG (Bärbel)"
                overview = client.get(f"/api/projects/{project_id}", headers=administrator)
                assert overview.json()["project"]["name"] == "RG (Bärbel)"
            elif scenario == "create_taken":
                _assert_problem(
                    client.post(
                        "/api/projects", headers=administrator, json={"name": "Fictional project"}
                    ),
                    409,
                    "resource_already_exists",
                )
            else:
                other = client.post(
                    "/api/projects", headers=administrator, json={"name": "Other project"}
                )
                assert other.status_code == 201, other.text
                if scenario == "rename_taken":
                    _assert_problem(
                        client.put(rename, headers=administrator, json={"name": "Other project"}),
                        409,
                        "resource_already_exists",
                    )
                else:
                    deleted = client.post(
                        f"/api/projects/{other.json()['id']}/deletion",
                        headers=administrator,
                        json={"typed_name": "Other project"},
                    )
                    assert deleted.status_code == 200, deleted.text
                    if scenario == "deleted_create":
                        reused = client.post(
                            "/api/projects", headers=administrator, json={"name": "Other project"}
                        )
                        assert reused.status_code == 201, reused.text
                        return
                    renamed = client.put(
                        rename, headers=administrator, json={"name": "Other project"}
                    )
                    assert renamed.status_code == 200, renamed.text
                    created = client.post(
                        "/api/projects", headers=administrator, json={"name": "Fictional project"}
                    )
                    assert created.status_code == 201, created.text
    finally:
        release_test_database(settings)
