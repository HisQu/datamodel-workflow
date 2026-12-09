"""A screen reads what a project binds to a role (PG-5), such as its view profile (abox-view.md
AB-5): the item at the role, for a reader of the project; a role it doesn't bind is not found.
Fictional projects, people and terms only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.api.project_groups import let_sole_curators_merge
from tests.api.test_pinned_library_reads import _merged
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

PROFILE: Final[dict[str, JsonValue]] = {
    "evidence": {"classes": ["http://example.invalid/fictional#Mention"]}
}
MODULE: Final = (
    "<http://example.invalid/fictional#Mention> a <http://www.w3.org/2002/07/owl#Class> .\n"
)


def _created(content: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {
        "operation": "create",
        "content": {
            "kind": "artifact",
            "media_type": "application/json",
            "derived_from": [],
            **content,
        },
    }


def test_a_reader_opens_the_item_a_role_binds_and_an_unbound_role_is_not_found(
    tmp_path: Path,
) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
            profile = _created({"name": "View", "schema": "dmw-abox-view/1", "content": PROFILE})
            view = _merged(client, administrator, project_id, administrator_id, [profile])
            [reference] = [str(at(item, "new")) for item in each(view, "items")]
            roles: dict[str, JsonValue] = {"abox_view": reference.split("@")[0]}
            bindings = _created(
                {
                    "name": "Bindings",
                    "schema": "dmw-bindings/1",
                    "content": {"module": "project", "libraries": {}, "roles": roles},
                }
            )
            # The document view names its class: the data model declares it (DV-3).
            module: dict[str, JsonValue] = {
                "operation": "create",
                "content": {"kind": "ontology_module", "name": "Fictional", "turtle": MODULE},
            }
            _merged(client, administrator, project_id, administrator_id, [bindings, module])
            roles_path = f"/api/projects/{project_id}/content/roles"

            bound = client.get(f"{roles_path}/abox_view", headers=reader)

            assert bound.status_code == 200, bound.text
            assert bound.json()["reference"] == reference
            assert bound.json()["definition"]["content"] == PROFILE
            unbound = client.get(f"{roles_path}/label_list", headers=reader)
            _assert_problem(unbound, 404, "resource_not_found")
    finally:
        release_test_database(settings)
