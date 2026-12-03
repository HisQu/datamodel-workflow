"""Two changes under review whose checks find warnings, for the walk of what each finding
concerns and whether the change brought it (Johannes, 3 Dec 12:05), staged for
`just sandbox walk`.

    python -m tests.e2e.check_findings_world --sandbox-stage

A merged fictional model whose terms the DMW library's "Ontology quality" shapes warn about
(a benefice without a definition, two classes with the same English label), with those
shapes as the project's own item: a sandbox stack stops before its background install of the
DMW library ends, so the library's file is staged as it is. Then two proposed changes:
- "nothing-new": a new competency question; the model is unchanged, so every warning was
  already there;
- "new-warning": a new class without a definition, so one warning is the change's own.
The stage's administrator, Ada Fictional, proposes both. Fictional people, texts and terms only.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

ONTOLOGY: Final = "https://example.invalid/fictional-quality"
PREFIXES: Final = (
    f"@prefix ex: <{ONTOLOGY}#> .\n"
    "@prefix dcterms: <http://purl.org/dc/terms/> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n"
)
MODEL: Final = f"""
<{ONTOLOGY}> a owl:Ontology ; dcterms:title "Fictional benefices"@en ;
    dcterms:license <https://creativecommons.org/licenses/by/4.0/> ; owl:versionInfo "1.0.0" .
ex:Benefice a owl:Class ; rdfs:label "benefice"@en , "Pfründe"@de .
ex:Abbey a owl:Class ; rdfs:label "abbey"@en , "Abtei"@de ;
    skos:definition "A fictional abbey."@en .
ex:Priory a owl:Class ; rdfs:label "abbey"@en , "Priorat"@de ;
    skos:definition "A fictional priory."@en .
"""
QUALITY: Final = "".join(
    line
    for line in (Path(__file__).resolve().parents[2] / "seed" / "library" / "items" / "shapes")
    .joinpath("ontology-quality.ttl")
    .read_text(encoding="utf-8")
    .splitlines(keepends=True)
    # The library item's header names its item; the project's copy is an item of its own.
    if not line.startswith(("# dmw-shapes/", "# item_id:", "# name:", "# inference:"))
)
NEW_CLASS: Final = 'ex:Grange a owl:Class ; rdfs:label "grange"@en , "Grangie"@de .\n'
QUESTION: Final[dict[str, JsonValue]] = {
    "kind": "competency_question",
    "question": "Which fictional benefices lie in Sonstwo?",
    "sparql": None,
    "example_answer": "None yet",
    "expected_result": None,
    "tags": ["fictional"],
}


def _proposed(world: ApiWorld, title: str, edits: list[JsonValue]) -> dict[str, JsonValue]:
    return _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={"title": title, "edits": edits},
            headers=world.headers,
        ),
        201,
    )


def _merged_model(world: ApiWorld) -> str:
    """The model merged, acknowledging what its checks found; the module's `item_id@blob`."""
    view = _proposed(
        world,
        "A fictional model of benefices",
        [
            {
                "operation": "create",
                "content": {
                    "kind": "ontology_module",
                    "name": "Fictional benefices",
                    "turtle": PREFIXES + MODEL,
                },
            },
            {
                "operation": "create",
                "content": {"kind": "shapes", "name": "Ontology quality", "turtle": QUALITY},
            },
        ],
    )
    change_set = f"/api/content/change-sets/{at(view, 'change_set', 'change_set_id')}"
    merge: dict[str, JsonValue] = {"reviewed_head": view["head"], "reason": "Fictional base."}
    merged = world.client.post(f"{change_set}/merge", json=merge, headers=world.headers)
    if merged.status_code == 409:
        review = _ok(world.client.get(f"{change_set}/review", headers=world.headers))
        merge["acknowledgement"] = {
            "check_run_id": str(at(review, "review", "checks", "check_run_id")),
            "conflict_check_id": str(at(review, "conflict_check", "conflict_check_id")),
            "note": "The fictional model's warnings are known.",
        }
        merged = world.client.post(f"{change_set}/merge", json=merge, headers=world.headers)
    _ok(merged)
    [module] = [
        str(at(item, "new"))
        for item in each(view, "items")
        if at(item, "kind") == "ontology_module"
    ]
    return module


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    module = _merged_model(world)
    item_id, blob = module.split("@")
    nothing_new = _proposed(
        world, "Ask where the benefices lie", [{"operation": "create", "content": QUESTION}]
    )
    new_warning = _proposed(
        world,
        "Add granges",
        [
            {
                "operation": "patch_rdf",
                "kind": "ontology_module",
                "item_id": item_id,
                "based_on": blob,
                "add_turtle": PREFIXES + NEW_CLASS,
                "remove_turtle": PREFIXES,
            }
        ],
    )
    pages = {
        "nothing-new": f"/reviews/{at(nothing_new, 'change_set', 'change_set_id')}",
        "new-warning": f"/reviews/{at(new_warning, 'change_set', 'change_set_id')}",
    }
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
