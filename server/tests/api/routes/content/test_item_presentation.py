"""Spec: #287 and the design note's viewer contract (§3): the item page asks module B which
viewer shows an exact item version, and the data-model viewer reads the terms of that one graph
at that version, nothing it imports, not a later version of the module, read without a project and
refused exactly as the item is (S2 review B2). Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.routes.data.knowledge_world import member, ok
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_role_item_reads import _created
from tests.api.threads_setup import SERVER_ORIGIN, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

_PREFIXES = (
    "@prefix e: <https://example.invalid/birds#> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
)


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _new(merged: dict[str, JsonValue], kind: str) -> str:
    return next(str(at(item, "new")) for item in each(merged, "items") if at(item, "kind") == kind)


def test_an_item_page_shows_each_version_in_the_viewer_module_b_names(api_world: ApiWorld) -> None:
    client, headers, project = api_world.client, api_world.headers, api_world.project_id
    actor = str(at(ok(client.get("/api/accounts/sessions/current", headers=headers)), "user", "id"))
    first = _merged(
        client,
        headers,
        project,
        actor,
        [
            {
                "operation": "create",
                "content": {
                    "kind": "ontology_module",
                    "name": "Fictional birds",
                    "turtle": _PREFIXES + "e:Bird a owl:Class .\ne:Wren a owl:Class .\n",
                },
            },
            _created({"name": "Notes", "schema": "notes/1", "content": {"note": "Fictional."}}),
        ],
    )
    module, notes = _new(first, "ontology_module"), _new(first, "artifact")
    module_id, module_blob = module.split("@")

    def shown(reference: str) -> object:
        body = ok(client.get(f"/api/content/items/{reference}/presentation", headers=headers))
        return at(body, "view")

    def terms(reference: str) -> list[str]:
        path = f"/api/content/items/{reference}/terms"
        return sorted(
            str(at(term, "iri")) for term in each(ok(client.get(path, headers=headers)), "terms")
        )

    assert (shown(module), shown(notes)) == ("data_model", "artifact_content")
    # A later version of the module: the page of the first still lists the first's terms.
    _merged(
        client,
        headers,
        project,
        actor,
        [
            {
                "operation": "replace",
                "item_id": module_id,
                "based_on": module_blob,
                "content": {
                    "kind": "ontology_module",
                    "name": "Fictional birds",
                    "turtle": _PREFIXES + "e:Bird a owl:Class .\n",
                },
            }
        ],
    )
    birds = "https://example.invalid/birds#"
    assert terms(module) == [f"{birds}Bird", f"{birds}Wren"]
    # A file of another kind declares no terms.
    path = f"/api/content/items/{notes}/terms"
    assert client.get(path, headers=headers).status_code == 404
    # Someone who may not read the module is refused its terms exactly as the module itself.
    outsider, _ = member(api_world, "outsider@example.invalid", None)

    def refusal(path: str) -> tuple[int, object]:
        response = client.get(path, headers=outsider)
        return response.status_code, at(response.json(), "code")

    item = refusal(f"/api/content/items/{module}")
    assert item[0] in {403, 404}
    assert refusal(f"/api/content/items/{module}/terms") == item
