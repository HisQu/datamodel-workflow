"""Two data-model updates under review, for the walk of what the conflict check tells (#250),
staged for `just sandbox walk`.

    python -m tests.e2e.model_update_world --sandbox-stage

A merged fictional model with an example and a competency question that use its grant,
petitioner, value state and estimated value, then two proposed updates of the model:
- "additive": a new subclass of a used class, a new property pointing to used classes, and the
  estimated value's domain widened to a union; no term the items use changes;
- "real": the petitioner's range narrowed to a new subclass of person and the grant relabelled;
  both items use both terms.
The stage's administrator, Ada Fictional, proposes both. Fictional people, texts and terms only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

EX: Final = "https://example.invalid/fictional-update#"
PREFIXES: Final = (
    f"@prefix ex: <{EX}> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
)
MODEL: Final = """
ex:Event a owl:Class ; rdfs:label "event"@en , "Ereignis"@de .
ex:State a owl:Class ; rdfs:label "state"@en , "Zustand"@de .
ex:Person a owl:Class ; rdfs:label "person"@en , "Person"@de .
ex:Grant a owl:Class ; rdfs:label "grant"@en , "Gnadenerweis"@de ; rdfs:subClassOf ex:Event .
ex:ValueState a owl:Class ; rdfs:label "value state"@en , "Wertzustand"@de ;
    rdfs:subClassOf ex:State .
ex:petitioner a owl:ObjectProperty ; rdfs:label "petitioner"@en , "Petent"@de ;
    rdfs:domain ex:Grant ; rdfs:range ex:Person .
ex:estimatedValue a owl:DatatypeProperty ; rdfs:label "estimated value"@en , "Schätzwert"@de .
ex:estimatedValue rdfs:domain ex:ValueState .
"""
ADDITIVE: Final = (
    """
ex:Mandate a owl:Class ; rdfs:label "mandate"@en , "Mandat"@de ; rdfs:subClassOf ex:Event .
ex:JointValueState a owl:Class ; rdfs:label "joint value state"@en ,
    "gemeinsamer Wertzustand"@de ; rdfs:subClassOf ex:State .
ex:jointlyValued a owl:ObjectProperty ; rdfs:label "jointly valued"@en ,
    "gemeinsam bewertet"@de ; rdfs:domain ex:JointValueState ; rdfs:range ex:Grant .
ex:estimatedValue rdfs:domain [ a owl:Class ; owl:unionOf ( ex:ValueState ex:JointValueState ) ] .
""",
    "ex:estimatedValue rdfs:domain ex:ValueState .\n",
)
REAL: Final = (
    """
ex:Cleric a owl:Class ; rdfs:label "cleric"@en , "Kleriker"@de ; rdfs:subClassOf ex:Person .
ex:petitioner rdfs:range ex:Cleric .
ex:Grant rdfs:label "papal grace"@en .
""",
    'ex:petitioner rdfs:range ex:Person .\nex:Grant rdfs:label "grant"@en .\n',
)
EXAMPLE: Final[dict[str, JsonValue]] = {
    "kind": "few_shot_example",
    "name": "A fictional petition",
    "input_text": "Ortwin Fabelmann petitions for a fictional chapel in Sonstwo, worth 8 marks.",
    "source": None,
    "output_turtle": PREFIXES
    + "ex:grant1 a ex:Grant ; ex:petitioner ex:ortwin .\nex:ortwin a ex:Person .\n"
    + 'ex:value1 a ex:ValueState ; ex:estimatedValue "8" .\n',
    "notes": "",
    "tags": ["fictional"],
}
QUESTION: Final[dict[str, JsonValue]] = {
    "kind": "competency_question",
    "question": "Who petitioned for a fictional grant?",
    "sparql": (
        f"PREFIX ex: <{EX}>\n"
        "SELECT ?person WHERE { ?grant a ex:Grant ; ex:petitioner ?person . }\n"
    ),
    "example_answer": "Ortwin Fabelmann",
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


def _merged_base(world: ApiWorld) -> str:
    """The base merged, acknowledging the question nobody can check yet; the module's
    `item_id@blob`."""
    view = _proposed(
        world,
        "A fictional model with an example and a question",
        [
            {
                "operation": "create",
                "content": {
                    "kind": "ontology_module",
                    "name": "Fictional grants",
                    "turtle": PREFIXES + MODEL,
                },
            },
            {"operation": "create", "content": EXAMPLE},
            {"operation": "create", "content": QUESTION},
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
            "note": "The fictional question has no expected answer yet.",
        }
        merged = world.client.post(f"{change_set}/merge", json=merge, headers=world.headers)
    _ok(merged)
    [module] = [
        str(at(item, "new"))
        for item in each(view, "items")
        if at(item, "kind") == "ontology_module"
    ]
    return module


def _update(world: ApiWorld, module: str, title: str, patch: tuple[str, str]) -> str:
    item_id, blob = module.split("@")
    add, remove = patch
    view = _proposed(
        world,
        title,
        [
            {
                "operation": "patch_rdf",
                "kind": "ontology_module",
                "item_id": item_id,
                "based_on": blob,
                "add_turtle": PREFIXES + add,
                "remove_turtle": PREFIXES + remove,
            }
        ],
    )
    return str(at(view, "change_set", "change_set_id"))


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    module = _merged_base(world)
    additive = _update(world, module, "Add mandates and joint values", ADDITIVE)
    real = _update(world, module, "Petitioners are clerics", REAL)
    pages = {"additive": f"/reviews/{additive}", "real": f"/reviews/{real}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names both reviews
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
