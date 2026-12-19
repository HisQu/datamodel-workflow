"""Move dependents (#282): a change set that gives an item a new version lists the items that
still pin its older one, with the edits that move them and the Workflows that run them; a
reviewer commits those into the same change set on the head they were read on, and a head that
moved since is refused. Fictional project and items."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_process_contract_routes import _human_step, _workflow
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration


def _new(view: JsonValue) -> list[str]:
    return [str(at(item, "new")) for item in each(view, "items")]


def test_a_change_set_moves_the_workflow_that_pins_the_step_it_changes(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project, curator, curator_id, _ = _project_with_reader(client)
            (step,) = _new(
                _merged(
                    client, curator, project, curator_id, [_human_step("Check our draft", ["text"])]
                )
            )
            workflow_edit: dict[str, JsonValue] = {
                "operation": "create",
                "content": _workflow(step, "Checks a draft."),
            }
            (workflow,) = _new(_merged(client, curator, project, curator_id, [workflow_edit]))
            changed: dict[str, JsonValue] = {
                **_human_step("Check the library draft", ["text"]),
                "operation": "replace",
                "item_id": step.split("@")[0],
            }
            proposed = client.post(
                f"/api/projects/{project}/content/change-sets",
                json={"title": "A clearer check", "edits": [changed]},
                headers=curator,
            )
            assert proposed.status_code == 201, proposed.text
            change_set = str(at(proposed.json(), "change_set", "change_set_id"))
            (new_step,) = _new(proposed.json())
            route = f"/api/content/change-sets/{change_set}/dependents"

            listed = client.get(route, headers=curator)

            assert listed.status_code == 200, listed.text
            (move,) = each(listed.json(), "moves")
            assert at(move, "kind") == "workflow"
            assert at(move, "moved_from") == workflow
            head = str(at(listed.json(), "head"))
            assert head == at(proposed.json(), "head")

            commits = f"/api/content/change-sets/{change_set}/commits"
            edits = at(listed.json(), "edits")
            moved = client.post(
                commits, json={"expected_head": head, "edits": edits}, headers=curator
            )

            assert moved.status_code == 200, moved.text
            assert sorted(_new(moved.json())) == sorted([new_step, str(at(move, "moved_to"))])
            again = client.get(route, headers=curator)
            assert each(again.json(), "moves") == []  # the Workflow now runs the new step

            stale = client.post(
                commits, json={"expected_head": head, "edits": edits}, headers=curator
            )

            _assert_problem(stale, 409, "content_version_conflict")
    finally:
        release_test_database(settings)
