"""What is pinned into a project is visible to its members (JD-2): a reader of a project
opens an item of the library version its `main` pins, without being a member of the
library; the library's drafts stay closed to them. Fictional projects and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from dmw.kernel.ids import ItemId
from tests.api.project_groups import curate_kind, curates, let_sole_curators_merge
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration


def test_a_member_reads_a_pinned_library_item_through_the_project(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            _read_through_the_pin(client)
    finally:
        release_test_database(settings)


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
    """Propose and merge; `curator_id` (whom `headers` signs in) curates each kind the change
    touches, through a group, where none of their groups lets them yet."""
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        json={"title": "Fictional change", "edits": edits},
        headers=headers,
    )
    assert proposed.status_code == 201, proposed.text
    view: dict[str, JsonValue] = proposed.json()
    for kind in {str(item["kind"]) for item in proposed.json()["items"]}:
        # A project's creator curates every kind already, through Curators (creator_curates).
        if not curates(client, headers, project_id, curator_id, kind):
            curate_kind(client, headers, project_id, curator_id, kind)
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
    let_sole_curators_merge(client, administrator, project_id, "governance")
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
    # Before the pin no project shows the item to the reader: its projects are refused as it is.
    assert _same_answer(client, reader, str(reference)) == 403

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
    # Spec: F63, Johannes 1 Dec 08:41: the item says where it lives, the library by name, to
    # whoever reads it through the pin.
    assert at(read.json(), "home") == {
        "project_id": library_id,
        "project_name": "Fictional library",
        "basis": False,
    }
    assert client.get(f"{item_path}/file", headers=reader).status_code == 200
    draft_path = f"/api/content/items/{unpublished}"
    _assert_problem(client.get(draft_path, headers=reader), 403, "permission_denied")
    _assert_problem(client.get(f"{draft_path}/file", headers=reader), 403, "permission_denied")
    _answers_where_the_item_shows(
        client,
        reader,
        administrator,
        pinned=str(reference),
        unpublished=str(unpublished),
        project_id=project_id,
    )


def _same_answer(client: TestClient, headers: dict[str, str], reference: str) -> int:
    """The projects of an item version answer a refusal or a miss exactly as the item's own
    read does: the same status and problem, apart from the address asked and its request ID."""
    read = client.get(f"/api/content/items/{reference}", headers=headers)
    listed = client.get(f"/api/content/items/{reference}/projects", headers=headers)
    assert listed.status_code == read.status_code, listed.text
    asked = {"instance", "request_id"}
    read_problem: dict[str, JsonValue] = read.json()
    listed_problem: dict[str, JsonValue] = listed.json()
    assert {key: value for key, value in listed_problem.items() if key not in asked} == {
        key: value for key, value in read_problem.items() if key not in asked
    }
    return read.status_code


def _answers_where_the_item_shows(
    client: TestClient,
    reader: dict[str, str],
    administrator: dict[str, str],
    *,
    pinned: str,
    unpublished: str,
    project_id: str,
) -> None:
    """Spec: Q-37 cut 2: a page of an item opens in a project that shows it to the caller. The
    reader can't read the library, which owns the item, so only the project pinning it shows it,
    and it is not named as the item's own: a form there saves a copy (audit E3, Sol R2-1)."""
    listed = client.get(f"/api/content/items/{pinned}/projects", headers=reader)
    assert listed.status_code == 200, listed.text
    assert listed.json() == {"project_ids": [project_id], "own_project_id": None}
    # The administrator reads the library: it comes first and is named as the item's own.
    owned = client.get(f"/api/content/items/{pinned}/projects", headers=administrator).json()
    assert at(owned, "own_project_id") == each(owned, "project_ids")[0] != project_id
    # The library's draft: refused, as its read is.
    assert _same_answer(client, reader, unpublished) == 403
    # An item no project holds, and a version its item never had: not found, as their reads are.
    item_id = pinned.split("@", 1)[0]
    assert _same_answer(client, reader, f"{ItemId.generate()}@{'1' * 40}") == 404
    assert _same_answer(client, administrator, f"{item_id}@{'2' * 40}") == 404
