"""The world of the review findings walk (#235, #236) and the question review walk (CU-3) for
`just sandbox walk`: one modelling Run whose proposed change set adds a competency question and a
shapes item and changes a merged question, so that its review shows both questions and its check
step finds a violation, a warning and an info. Beside it, `imported`: the CQ Manager's fictional
export, proposed through its own route: a change set of questions alone, none checked yet.

    python -m tests.e2e.review_findings_world --sandbox-stage

The Run follows the acceptance script (`tests/e2e/acceptance_script.py`) up to its proposal; the
proposal adds to the script's own edits the question and the shapes. The demo's shapes still find
the violation the script's inconsistent example trips; the added shapes find a warning and an info
on the same example. Fictional people, texts and questions only.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.rdf_vocabularies import XSD
from tests.api.library_extraction import connected_connector
from tests.api.threads_setup import accept_turn, build_api_world
from tests.e2e.acceptance_demo import (
    as_object,
    attach,
    call,
    finish_agent,
    proposed_change_set,
    seed_demo,
    start_run,
)
from tests.e2e.acceptance_script import (
    MODELLING_WORKFLOW,
    ONTOLOGY,
    PARISH_CHURCH,
    annotate,
    check_report,
    confirm_annotations,
    example,
)
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.seed.seed_files import PETITIONS
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.e2e.acceptance_demo import Demo

QUESTION: Final = (
    "Whom, if anyone, does a fictional provision name as the benefice's former holder?"
)
"""Its commas and apostrophe show that the card keeps the question as written (#235)."""

CHANGED_QUESTION: Final = "01a153ae-35c1-736a-b530-cda317892297"
"""The seed's "What is a benefice worth each year, and in which currency?"."""
_DECIMAL: Final = XSD["decimal"].value
_DATA: Final = "http://example.invalid/petitions/data/"
ANNUAL_VALUES: Final[list[JsonValue]] = [
    [f"<{_DATA}st-peter-sonstwo-benefice>", f'"4.0"^^<{_DECIMAL}>', '"fl."'],
    [f"<{_DATA}irgendwo-vicarage>", f'"12.0"^^<{_DECIMAL}>', '"m. arg."'],
]
"""What the seed's two worked examples say, so that the question still passes."""
EXPORT: Final = Path(__file__).parents[1] / "content" / "fixtures" / "cq-manager-fictional.csv"

SHAPES: Final = f"""@prefix pet: <{PETITIONS}> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .

pet:PersonLabelShape a sh:NodeShape ;
    sh:targetClass pet:Person ;
    sh:property [
        sh:path rdfs:label ;
        sh:minCount 1 ;
        sh:severity sh:Warning ;
        sh:message "A fictional person should carry a label for the reader." ;
    ] .

pet:BeneficeLabelShape a sh:NodeShape ;
    sh:targetClass pet:Benefice ;
    sh:property [
        sh:path rdfs:label ;
        sh:minCount 1 ;
        sh:severity sh:Info ;
        sh:message "A fictional benefice may carry a label naming its church." ;
    ] .
"""


def _propose(demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    """The script's proposal (`propose_model_change`) with the question and the shapes added."""
    assert at(start, "step_key") == "propose"
    accept_turn(connector, start)
    merged = demo.reference(CHANGED_QUESTION)
    edits: list[JsonValue] = [
        {
            "operation": "replace",
            "item_id": CHANGED_QUESTION,
            "based_on": merged.split("@")[1],
            "content": {
                **as_object(demo.get(f"/content/items/{merged}")["competency_question"]),
                "example_answer": "Eight fictional marks a year.",
                "expected_result": {
                    "kind": "solutions",
                    "variables": ["benefice", "amount", "currency"],
                    "rows": ANNUAL_VALUES,
                },
                "tags": ["benefices", "values"],
            },
        },
        {
            "operation": "patch_rdf",
            "kind": "ontology_module",
            "item_id": ONTOLOGY,
            "based_on": demo.reference(ONTOLOGY).split("@")[1],
            "add_turtle": PARISH_CHURCH,
            "remove_turtle": "",
        },
        {"operation": "create", "content": example(consistent=False)},
        {
            "operation": "create",
            "content": {
                "kind": "competency_question",
                "question": QUESTION,
                "sparql": (
                    f"PREFIX pet: <{PETITIONS}>\n"
                    "SELECT ?person WHERE { ?person a pet:Person . }\n"
                ),
                "example_answer": "Ortwin Fabelmann",
                "expected_result": {"kind": "at_least_one_solution"},
                "inference": "owl_2_rl",
                "tags": ["fictional"],
            },
        },
        {
            "operation": "create",
            "content": {"kind": "shapes", "name": "Fictional reader shapes", "turtle": SHAPES},
        },
    ]
    proposed = call(
        demo,
        start,
        "propose_change_set",
        {"title": "Model Ortwin's provision, with a question", "edits": edits},
    )
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(
        connector, start, "Proposed a parish church class, the entry's model and a question."
    )


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    demo = seed_demo(world)
    ada = administrator(world)
    with connected_connector(world) as connector:
        thread = start_run(
            demo, demo.reference(MODELLING_WORKFLOW), "Model Ortwin's entry, with a question"
        )
        annotate(demo, connector, attach(demo, thread, connector))
        confirm_annotations(demo, thread)
        _propose(demo, connector, demo.next_start(connector))
        report = check_report(demo, thread)
    severities = {
        str(at(finding, "severity"))
        for result in each(report, "results")
        for finding in each(result, "findings")
    }
    assert severities >= {"violation", "warning", "info"}, compact_json_text(report)
    imported = demo.post(
        f"/projects/{demo.project_id}/content/competency-question-imports",
        {"csv": EXPORT.read_text(encoding="utf-8"), "export_date": "2026-10-20"},
        status=200,
    )
    pages = {
        "run": f"/threads/{thread}",
        "review": f"/reviews/{proposed_change_set(demo, thread)}",
        "imported": f"/reviews/{at(imported, 'change_set', 'change_set_id')}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run and its review
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
