"""Each viewer module B names for an item version's page (#287), for the walk of the item
pages, staged for `just sandbox walk`.

    python -m tests.e2e.item_viewers_world --sandbox-stage

One fictional project, merged: two ontology modules, the second's class a kind of a class the
first declares (a parent from a sibling module); a module that declares only the root; a shapes
graph of node shapes, which declares no terms; a prompt in Markdown and one whose text is only a
line break; and an artifact. Each item's page is named for the walks. The stage's
administrator, Ada Fictional, merges them. Fictional people, texts and terms only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from tests.api.test_pinned_library_reads import _merged
from tests.api.test_role_item_reads import _created
from tests.api.threads_setup import build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

PREFIXES: Final = (
    "@prefix ex: <https://example.invalid/abbeys#> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
)
# Each item by the page name a walk opens it with.
ITEMS: Final[dict[str, dict[str, JsonValue]]] = {
    "places": {
        "kind": "ontology_module",
        "name": "Fictional places",
        "turtle": PREFIXES + 'ex:Place a owl:Class ; rdfs:label "place"@en , "Ort"@de .\n',
    },
    "abbeys": {
        "kind": "ontology_module",
        "name": "Fictional abbeys",
        "turtle": PREFIXES + "ex:Abbey a owl:Class ; rdfs:subClassOf ex:Place .\n",
    },
    "root": {
        "kind": "ontology_module",
        "name": "Fictional root",
        "turtle": PREFIXES + "owl:Thing a owl:Class .\n",
    },
    "shapes": {
        "kind": "shapes",
        "name": "Fictional abbey checks",
        "turtle": PREFIXES + "ex:AbbeyShape a sh:NodeShape ; sh:targetClass ex:Abbey .\n",
    },
    "prompt": {
        "kind": "prompt",
        "name": "Summarise a fictional charter",
        "text": "# Summarise\n\nSummarise the fictional abbey's charter in three sentences.\n",
    },
    "empty-prompt": {"kind": "prompt", "name": "A fictional prompt without text", "text": "\n"},
}
ARTIFACT: Final[dict[str, JsonValue]] = {
    "name": "Fictional notes",
    "schema": "notes/1",
    "content": {"note": "A fictional note on the abbey."},
}


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    created: list[dict[str, JsonValue]] = [
        {"operation": "create", "content": content} for content in ITEMS.values()
    ]
    edits = [*created, _created(ARTIFACT)]
    merged = _merged(world.client, world.headers, world.project_id, ada.user_id, edits)
    references = {str(at(item, "name")): str(at(item, "new")) for item in each(merged, "items")}
    names = {
        **{page: str(content["name"]) for page, content in ITEMS.items()},
        "artifact": "Fictional notes",
    }
    pages = {page: f"/items/{references[name]}" for page, name in names.items()}
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
