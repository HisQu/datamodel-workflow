"""A reader downloads one reviewed Workflow version as a draft Workflow RO-Crate (GW-11): a
valid Workflow RO-Crate 1.1 whose main entity is that version, with the step it runs and
its typed input; made only at the latest reviewed version, with what its floating selectors
read and a process graph of that version (Sol r1 of the package). Fictional projects and
people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.api.test_pinned_library_reads import _bindings, _merged
from tests.api.test_process_contract_routes import _human_step, _workflow
from tests.content.fictional_definitions import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.ontology_releases.test_workflow_crate import (
    assert_valid_workflow_crate,
    linked,
)
from tests.content.versioning.test_change_set_routes import _project_with_reader
from tests.fictional_ontologies import CLASS_LABEL_SHAPES_TURTLE
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from tests.content.ontology_releases.test_workflow_crate import Entities

pytestmark = pytest.mark.mongo_integration


def test_a_reader_downloads_a_workflow_version_as_a_valid_crate(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            made = _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [_human_step("Check our draft", ["text"])],
            )
            (step,) = [str(at(item, "new")) for item in each(made, "items")]
            merged = _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [{"operation": "create", "content": _workflow(step, "A fictional check.")}],
            )
            (workflow,) = [str(at(item, "new")) for item in each(merged, "items")]

            crate = client.get(
                f"/api/projects/{project_id}/content/workflows/{workflow}/ro-crate", headers=reader
            )
            unknown = client.get(
                f"/api/projects/{project_id}/content/workflows/{step}/ro-crate", headers=reader
            )

            assert crate.status_code == 200, crate.text
            assert crate.headers["content-type"] == "application/zip"
            entities = assert_valid_workflow_crate(crate.content, tmp_path / "crate")
            main = linked(entities, entities["./"], "mainEntity")
            assert at(main, "identifier") == workflow
            assert len(each(main, "step")) == 1
            check = linked(entities, main, "step", 0)
            assert at(linked(entities, check, "workExample"), "identifier") == step
            draft = linked(entities, main, "input", 0)
            assert (at(draft, "name"), at(draft, "valueRequired")) == ("draft", True)
            assert unknown.status_code == 404, unknown.text
    finally:
        release_test_database(settings)


def _created(view: dict[str, JsonValue]) -> list[str]:
    return [str(at(item, "new")) for item in each(view, "items")]


def _crate(
    client: TestClient,
    project_id: str,
    workflow: str,
    headers: dict[str, str],
    folder: Path,
    *,
    query: str = "",
) -> Entities:
    """The crate the route gives for `workflow`, valid and unpacked into `folder`."""
    crate = client.get(
        f"/api/projects/{project_id}/content/workflows/{workflow}/ro-crate{query}",
        headers=headers,
    )
    assert crate.status_code == 200, crate.text
    return assert_valid_workflow_crate(crate.content, folder)


def test_a_crate_is_made_at_the_latest_reviewed_version_not_at_an_unmerged_pin(
    tmp_path: Path,
) -> None:
    """A change set that pins a library is not reviewed yet, so the library's shapes, which
    the project could not read through it, never reach a crate, whatever commit is asked for."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            library_id = client.post(
                "/api/projects", json={"name": "Fictional library"}, headers=administrator
            ).json()["id"]
            shapes = {"kind": "shapes", "name": "Classes have labels"}
            _merged(
                client,
                administrator,
                library_id,
                administrator_id,
                [
                    _bindings("library", {}),
                    {
                        "operation": "create",
                        "content": {**shapes, "turtle": CLASS_LABEL_SHAPES_TURTLE},
                    },
                ],
            )
            (step,) = _created(
                _merged(
                    client,
                    administrator,
                    project_id,
                    administrator_id,
                    [_human_step("Check our draft", ["text"])],
                )
            )
            (workflow,) = _created(
                _merged(
                    client,
                    administrator,
                    project_id,
                    administrator_id,
                    [{"operation": "create", "content": _workflow(step, "A fictional check.")}],
                )
            )
            reviewed = client.get(f"/api/projects/{project_id}/content", headers=reader).json()
            library = client.get(f"/api/projects/{library_id}/content", headers=administrator)
            pin = _bindings("project", {library_id: library.json()["latest_version"]})
            proposed = client.post(
                f"/api/projects/{project_id}/content/change-sets",
                json={"title": "Pin the fictional library", "edits": [pin]},
                headers=administrator,
            )
            assert proposed.status_code == 201, proposed.text

            entities = _crate(
                client,
                project_id,
                workflow,
                reader,
                tmp_path / "crate",
                query=f"?version={proposed.json()['head']}",
            )

            parts = [str(at(part, "@id")) for part in each(entities["./"], "hasPart")]
            assert not [part for part in parts if part.startswith("shapes/")]
            assert str(reviewed["latest_version"]) in str(at(entities["./"], "description"))
    finally:
        release_test_database(settings)


def test_a_floating_selector_reads_the_current_version_beside_an_older_pin(
    tmp_path: Path,
) -> None:
    """W-5: one step pins the label list's first version, another names the item, which a run
    reads at its current version; the crate holds both versions."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            labels = LABELS.model_dump(mode="json")
            first = _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [
                    {"operation": "create", "content": ANNOTATION_PROMPT.model_dump(mode="json")},
                    {"operation": "create", "content": labels},
                ],
            )
            prompt, older = _kind_of(first, "prompt"), _kind_of(first, "label_list")
            pinned = annotation_step(prompt, older.split("@")[0]).model_dump(mode="json")
            selector = at(pinned, "definition", "placeholders", "labels", "selector")
            assert isinstance(selector, dict)
            selector["label_list"] = {"version": older}
            floating = annotation_step(prompt, older.split("@")[0]).model_dump(mode="json")
            floating_definition = at(floating, "definition")
            assert isinstance(floating_definition, dict)
            floating_definition["name"] = "Annotate entities again"
            steps = _created(
                _merged(
                    client,
                    administrator,
                    project_id,
                    administrator_id,
                    [
                        {"operation": "create", "content": pinned},
                        {"operation": "create", "content": floating},
                    ],
                )
            )
            (workflow,) = _created(
                _merged(
                    client,
                    administrator,
                    project_id,
                    administrator_id,
                    [{"operation": "create", "content": _two_steps(*steps)}],
                )
            )
            (current,) = _created(
                _merged(
                    client,
                    administrator,
                    project_id,
                    administrator_id,
                    [
                        {
                            "operation": "replace",
                            "item_id": older.split("@")[0],
                            "content": {**labels, "description": "The second fictional list."},
                        }
                    ],
                )
            )

            entities = _crate(client, project_id, workflow, reader, tmp_path / "crate")

            identifiers = {
                entity["identifier"]
                for entity in entities.values()
                if isinstance(entity, dict) and isinstance(entity.get("identifier"), str)
            }
            assert {older, current} <= identifiers
    finally:
        release_test_database(settings)


def test_an_older_workflow_version_s_crate_describes_that_version(tmp_path: Path) -> None:
    """After a new version replaced it on main, an earlier reviewed Workflow version's crate
    has a process graph of that earlier version, not of its replacement."""
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            (step,) = _created(
                _merged(
                    client,
                    administrator,
                    project_id,
                    administrator_id,
                    [_human_step("Check our draft", ["text"])],
                )
            )
            (earlier,) = _created(
                _merged(
                    client,
                    administrator,
                    project_id,
                    administrator_id,
                    [{"operation": "create", "content": _workflow(step, "The first version.")}],
                )
            )
            _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [
                    {
                        "operation": "replace",
                        "item_id": earlier.split("@")[0],
                        "content": _workflow(step, "The second version."),
                    }
                ],
            )

            _crate(client, project_id, earlier, reader, tmp_path / "crate")

            graph = (tmp_path / "crate" / "process-graph.ttl").read_text(encoding="utf-8")
            assert "The first version." in graph
            assert "The second version." not in graph
    finally:
        release_test_database(settings)


def _kind_of(view: dict[str, JsonValue], kind: str) -> str:
    (made,) = [str(at(item, "new")) for item in each(view, "items") if at(item, "kind") == kind]
    return made


def _two_steps(pinned: str, floating: str) -> dict[str, JsonValue]:
    """A Workflow of the two annotation steps, one after the other, nothing wired."""
    return {
        "kind": "workflow",
        "name": "Annotate twice",
        "description": "Annotate with the pinned list, then with the current one.",
        "structure": {"kind": "sequence"},
        "steps": [
            {"key": key, "step": step, "role": "main", "start": "automatic", "input_bindings": {}}
            for key, step in (("pinned", pinned), ("floating", floating))
        ],
        "exports": {},
        "derived_from": None,
    }
