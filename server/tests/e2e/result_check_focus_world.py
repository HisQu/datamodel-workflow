"""A world for `just sandbox walk` where a Run's check step finds one thing about its result
beside many about the data model (RG's extraction test, 4 Dec: 37 data model warnings buried
the one about the result): the seeded library's unit extraction on a project that pins it, run
with the fake connector and no LLM, up to the unit review. The fictional model declares its
ontology, so the library's Ontology quality shapes warn about its own terms (no definitions,
no licence); a project shape warns that a person's record names no place, which Ortwin's
extraction leaves out; two questions carry no expected answer, as RG's do.

- `checked`: the Run, its check step's report.

    python -m tests.e2e.result_check_focus_world --sandbox-stage

Each check run the stage makes is timed into its log ("check run ... s"), the data model alone
among them. Ada Fictional administers the project and hosts the Run. Fictional people only.
"""

from __future__ import annotations

import sys
import time
from typing import TYPE_CHECKING, Final

from dmw.content.services.change_sets.instance_data import InstanceDataService
from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import EX, MODEL
from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.acceptance_demo import step_outputs
from tests.e2e.chat_correction_world import _waiting_review
from tests.e2e.library_project import current_connector, pinned_project
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.fictional_ontologies import PREFIXES
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

ONTOLOGY: Final = f"""@prefix vann: <http://purl.org/vocab/vann/> .
<{EX.rstrip("#")}> a owl:Ontology ; vann:preferredNamespaceUri "{EX}" .
ex:livesIn rdfs:label "lives in"@en .
"""
"""The register's terms become the model's own, so the quality shapes read them."""
PLACE: Final = """
ex:PlaceShape a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:livesIn ; sh:minCount 1 ; sh:severity sh:Warning ;
        sh:message "A person's record names where the person lives." ] .
"""
QUESTIONS: Final = (
    ("Which persons are named?", f"SELECT ?person WHERE {{ ?person a <{EX}Person> }}"),
    ("Which monasteries are there?", f"SELECT ?house WHERE {{ ?house a <{EX}Monastery> }}"),
)


def _timed_check_runs() -> None:
    """Print each check run's wall time, so the walk measures what the data model alone costs."""
    run = InstanceDataService._run  # noqa: SLF001 - timed, not changed

    async def timed(self: InstanceDataService, *args: object, **kwargs: object) -> object:
        started = time.perf_counter()
        report = await run(self, *args, **kwargs)  # type: ignore[arg-type]
        print(f"check run {kwargs.get('kind')}: {time.perf_counter() - started:.3f} s")  # noqa: T201
        return report

    InstanceDataService._run = timed  # type: ignore[method-assign,assignment]  # noqa: SLF001


def _merged(world: ApiWorld, title: str, edits: list[JsonValue]) -> None:
    """Merged with the one confirmation its warnings and unanswered questions ask."""
    view = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={"title": title, "edits": edits},
            headers=world.headers,
        ),
        201,
    )
    change_set = f"/api/content/change-sets/{at(view, 'change_set', 'change_set_id')}"
    merge: dict[str, JsonValue] = {"reviewed_head": view["head"], "reason": "Fictional model."}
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


def _stage(client: TestClient) -> Seed:
    _timed_check_runs()
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    questions: list[JsonValue] = [
        {
            "operation": "create",
            "content": {
                "kind": "competency_question",
                "question": question,
                "sparql": sparql,
                "example_answer": None,
                "expected_result": None,
                "tags": [],
            },
        }
        for question, sparql in QUESTIONS
    ]
    edits: list[JsonValue] = [
        {
            "operation": "create",
            "content": {
                "kind": "ontology_module",
                "name": "Fictional register header",
                "turtle": PREFIXES + ONTOLOGY,
            },
        },
        {
            "operation": "create",
            "content": {"kind": "shapes", "name": "Places", "turtle": PREFIXES + PLACE},
        },
        *questions,
    ]
    _merged(world, "The register's header, place shape and questions", edits)
    with current_connector(world) as connector:
        checked, _ = _waiting_review(project, connector, "Extract Ortwin, checked")
    report = at(step_outputs(project.demo, checked, "check"), "report", "value")
    for result in each(report, "results"):  # the stage's log says what each check kept
        print(  # noqa: T201
            "check",
            at(result, "title"),
            at(result, "status"),
            at(result, "finding_count"),
            at(result, "summary"),
        )
    project.demo.post(f"/threads/{checked}/detach", None, status=200)
    pages = {"checked": f"/threads/{checked}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
