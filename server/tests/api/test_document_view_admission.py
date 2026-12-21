"""A project's document view is checked with its data model before a change lands
(document-view.md DV-3): a renamed term the view still names blocks the merge, naming the field
and the term, and merges once the view is repaired in the same change; the review shows it with
the other merge blocks before anyone presses Merge (reviews.md R-3); a role that names no
document view blocks too; a project without a view merges data model changes as before.
Fictional projects, people and terms only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.api.project_groups import let_sole_curators_merge
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_role_item_reads import _created
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2 as httpx
    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

EX: Final = "https://example.invalid/fictional#"


def _module(person: str) -> str:
    return (
        f"@prefix ex: <{EX}> .\n@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"ex:{person} a owl:Class .\nex:name a owl:DatatypeProperty ;\n"
        "    <http://www.w3.org/2000/01/rdf-schema#subPropertyOf> ex:label .\n"
    )


def _view(person: str) -> dict[str, JsonValue]:
    """`ex:label` is declared only as the super-property of `ex:name`: a property by RDFS."""
    return {"evidence": {"classes": [f"{EX}{person}"], "properties": [f"{EX}name", f"{EX}label"]}}


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def _item_id(view: dict[str, JsonValue], kind: str) -> tuple[str, str]:
    """The item ID and blob of the one new item of `kind` a merged change made."""
    [reference] = [str(at(item, "new")) for item in each(view, "items") if at(item, "kind") == kind]
    item_id, blob = reference.split("@")
    return item_id, blob


def _merge(
    client: TestClient, headers: dict[str, str], project_id: str, edits: list[JsonValue]
) -> httpx.Response:
    """Propose `edits` and try to merge them, acknowledging what the review leaves open (a
    renamed term is a conflict finding), so only what blocks outright refuses; the response."""
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        json={"title": "Fictional change", "edits": edits},
        headers=headers,
    )
    assert proposed.status_code == 201, proposed.text
    change_set = f"/api/content/change-sets/{proposed.json()['change_set']['change_set_id']}"
    merge: dict[str, JsonValue] = {"reviewed_head": proposed.json()["head"], "reason": "Fictional."}
    merged = client.post(f"{change_set}/merge", json=merge, headers=headers)
    if merged.status_code != 409 or merged.json()["code"] != "review_acknowledgement_required":
        return merged
    review = client.get(f"{change_set}/review", headers=headers).json()
    acknowledgement: dict[str, JsonValue] = {
        "check_run_id": review["review"]["checks"]["check_run_id"],
        "conflict_check_id": review["conflict_check"]["conflict_check_id"],
        "note": "The fictional rename is intended.",
    }
    return client.post(
        f"{change_set}/merge", json={**merge, "acknowledgement": acknowledgement}, headers=headers
    )


def _replace(kind: str, item_id: str, blob: str, content: dict[str, JsonValue]) -> JsonValue:
    return {
        "operation": "replace",
        "item_id": item_id,
        "based_on": blob,
        "content": {"kind": kind, **content},
    }


def test_a_renamed_term_blocks_the_merge_until_the_view_is_repaired_in_the_same_change(
    client: TestClient,
) -> None:
    project_id, administrator, administrator_id, _reader = _project_with_reader(client)
    let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
    module: dict[str, JsonValue] = {
        "operation": "create",
        "content": {"kind": "ontology_module", "name": "Fictional", "turtle": _module("Person")},
    }
    view = _created(
        {"name": "Document view", "schema": "dmw-abox-view/1", "content": _view("Person")}
    )
    made = _merged(client, administrator, project_id, administrator_id, [module, view])
    module_id, module_blob = _item_id(made, "ontology_module")
    view_id, view_blob = _item_id(made, "artifact")
    bindings = _created(
        {
            "name": "Bindings",
            "schema": "dmw-bindings/1",
            "content": {"module": "project", "libraries": {}, "roles": {"abox_view": view_id}},
        }
    )
    _merged(client, administrator, project_id, administrator_id, [bindings])
    renamed = _replace(
        "ontology_module", module_id, module_blob, {"name": "Fictional", "turtle": _module("Human")}
    )

    refused = _merge(client, administrator, project_id, [renamed])

    _assert_problem(refused, 422, "definition_invalid")
    assert refused.json()["details"]["problems"] == [
        {
            "path": "abox_view.evidence.classes.0",
            "message": f"<{EX}Person> is no class of the data model.",
        }
    ]
    repaired = _replace(
        "artifact",
        view_id,
        view_blob,
        {
            "name": "Document view",
            "media_type": "application/json",
            "schema": "dmw-abox-view/1",
            "derived_from": [],
            "content": _view("Human"),
        },
    )
    merged = _merge(client, administrator, project_id, [renamed, repaired])
    assert merged.status_code == 200, merged.text


def test_the_review_shows_what_the_view_would_lose_before_the_merge(client: TestClient) -> None:
    """The owner's 16 Dec case: an import removed a class the bound view named, and the merge
    refused it only at the click. Real path: the routes over MongoDB."""
    project_id, administrator, administrator_id, _reader = _project_with_reader(client)
    let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
    module: dict[str, JsonValue] = {
        "operation": "create",
        "content": {"kind": "ontology_module", "name": "Fictional", "turtle": _module("Person")},
    }
    view = _created(
        {"name": "Document view", "schema": "dmw-abox-view/1", "content": _view("Person")}
    )
    made = _merged(client, administrator, project_id, administrator_id, [module, view])
    module_id, module_blob = _item_id(made, "ontology_module")
    view_id, _view_blob = _item_id(made, "artifact")
    bindings = _created(
        {
            "name": "Bindings",
            "schema": "dmw-bindings/1",
            "content": {"module": "project", "libraries": {}, "roles": {"abox_view": view_id}},
        }
    )
    _merged(client, administrator, project_id, administrator_id, [bindings])
    renamed = _replace(
        "ontology_module", module_id, module_blob, {"name": "Fictional", "turtle": _module("Human")}
    )
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        json={"title": "Fictional rename", "edits": [renamed]},
        headers=administrator,
    )
    assert proposed.status_code == 201, proposed.text
    change_set = proposed.json()["change_set"]["change_set_id"]

    review = client.get(f"/api/content/change-sets/{change_set}/review", headers=administrator)

    assert review.status_code == 200, review.text
    blocks = review.json()["merge_blocks"]
    assert blocks["blocked"] is True
    assert blocks["document_view"] == [
        {
            "field": "abox_view.evidence.classes.0",
            "term": f"{EX}Person",
            "role": "class",
            "message": f"<{EX}Person> is no class of the data model.",
        }
    ]
    # #336: the merge is not offered while only the view blocks it, and the block names its way on.
    assert blocks["remedies"] == {"document_view": ["request_changes"]}
    [merge] = [action for action in review.json()["actions"] if action["action"] == "merge"]
    assert merge["refusal"] == "merge_blocked"


def test_the_review_offers_the_view_update_that_clears_it_in_the_same_change(
    client: TestClient,
) -> None:
    """#283, 18 Dec: an import's merge failed on a view naming a term the release removes. The
    review offers the view without that term, in this change set; once committed, nothing in
    the view blocks the merge."""
    project_id, administrator, administrator_id, _reader = _project_with_reader(client)
    let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
    module: dict[str, JsonValue] = {
        "operation": "create",
        "content": {"kind": "ontology_module", "name": "Fictional", "turtle": _module("Person")},
    }
    view = _created(
        {"name": "Document view", "schema": "dmw-abox-view/1", "content": _view("Person")}
    )
    made = _merged(client, administrator, project_id, administrator_id, [module, view])
    module_id, module_blob = _item_id(made, "ontology_module")
    view_id, view_blob = _item_id(made, "artifact")
    bindings = _created(
        {
            "name": "Bindings",
            "schema": "dmw-bindings/1",
            "content": {"module": "project", "libraries": {}, "roles": {"abox_view": view_id}},
        }
    )
    _merged(client, administrator, project_id, administrator_id, [bindings])
    renamed = _replace(
        "ontology_module", module_id, module_blob, {"name": "Fictional", "turtle": _module("Human")}
    )
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        json={"title": "Fictional release", "edits": [renamed]},
        headers=administrator,
    )
    assert proposed.status_code == 201, proposed.text
    change_set = f"/api/content/change-sets/{proposed.json()['change_set']['change_set_id']}"
    offer = client.get(f"{change_set}/review", headers=administrator).json()["merge_blocks"][
        "document_view_update"
    ]
    assert (offer["item_id"], offer["based_on"]) == (view_id, view_blob)
    assert offer["content"]["content"] == {
        "evidence": {"classes": [], "properties": [f"{EX}name", f"{EX}label"]}
    }

    committed = client.post(
        f"{change_set}/commits",
        json={
            "expected_head": proposed.json()["head"],
            "edits": [
                {
                    "operation": "replace",
                    "item_id": offer["item_id"],
                    "based_on": offer["based_on"],
                    "content": offer["content"],
                }
            ],
        },
        headers=administrator,
    )

    assert committed.status_code in {200, 201}, committed.text
    blocks = client.get(f"{change_set}/review", headers=administrator).json()["merge_blocks"]
    assert blocks["document_view"] == []
    assert blocks["document_view_update"] is None


def test_a_role_that_names_no_document_view_blocks_the_merge(client: TestClient) -> None:
    project_id, administrator, administrator_id, _reader = _project_with_reader(client)
    let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
    other = _created(
        {"name": "Glossary", "schema": "dmw-term-glossary/1", "content": {"terms": []}}
    )
    made = _merged(client, administrator, project_id, administrator_id, [other])
    other_id, _blob = _item_id(made, "artifact")
    bindings = _created(
        {
            "name": "Bindings",
            "schema": "dmw-bindings/1",
            "content": {"module": "project", "libraries": {}, "roles": {"abox_view": other_id}},
        }
    )

    refused = _merge(client, administrator, project_id, [bindings])

    _assert_problem(refused, 422, "definition_invalid")
    [problem] = refused.json()["details"]["problems"]
    assert problem["path"] == "roles.abox_view"


def test_without_a_document_view_a_data_model_change_merges_as_before(
    client: TestClient,
) -> None:
    project_id, administrator, administrator_id, _reader = _project_with_reader(client)
    let_sole_curators_merge(client, administrator, project_id, "data_model", "governance")
    module: dict[str, JsonValue] = {
        "operation": "create",
        "content": {"kind": "ontology_module", "name": "Fictional", "turtle": _module("Person")},
    }
    made = _merged(client, administrator, project_id, administrator_id, [module])
    module_id, module_blob = _item_id(made, "ontology_module")

    merged = _merge(
        client,
        administrator,
        project_id,
        [
            _replace(
                "ontology_module",
                module_id,
                module_blob,
                {"name": "Fictional", "turtle": _module("Human")},
            )
        ],
    )

    assert merged.status_code == 200, merged.text
