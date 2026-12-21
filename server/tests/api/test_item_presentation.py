"""Spec: #287 and the design note's viewer contract (§3): the item page asks module B which
viewer shows an exact item version, and the data-model viewer reads the terms of that one graph
at that version, nothing it imports, not a later version of the module. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.routes.data.knowledge_world import ok
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_role_item_reads import _created
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

_PREFIXES = (
    "@prefix e: <https://example.invalid/birds#> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
)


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
        path = f"/api/projects/{project}/content/items/{reference}/terms"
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
    path = f"/api/projects/{project}/content/items/{notes}/terms"
    assert client.get(path, headers=headers).status_code == 404
