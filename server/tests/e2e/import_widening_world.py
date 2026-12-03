"""Two upstream imports that widen a class an accepted result uses, for the walk of the import
review in plain words (3 Dec, IM-DATA-MODEL; scripts/sandbox_runner/walks/import-widening.json).

    python -m tests.e2e.import_widening_world --sandbox-stage

The project pins a fictional offices module to `main` of a fictional upstream repository on
disk. A canonry is a benefice whose office is a canon; an accepted result says one. Upstream
then widens the canonry twice, each release naming itself in its file:
- `merged`: the library's "Import pinned ontology modules" Run that took 0.12.0 (a canon or a
  senior canon), its review merged in the Run;
- `review`: the Run that imports 0.13.0 (a regular canon too), waiting at its review;
- `older`: the overview of the content version before both, which a newer one now follows.
Ada Fictional administers the project and hosts the Runs, with the fake connector and no LLM.
Fictional people, texts, terms and repository only.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.rdf_vocabularies import RDF_TYPE
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import build_api_world
from tests.e2e.acceptance_demo import (
    completed,
    go_live,
    merge_in_review,
    proposed_change_set,
    waiting_step,
)
from tests.e2e.acceptance_script import check_report
from tests.e2e.library_project import (
    current_connector,
    pin_upstream_modules,
    pinned_project,
    upstream_pin,
)
from tests.e2e.model_update_world import accepted_result
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.e2e.library_project import PinnedProject

IMPORT: Final = "01a15b43-5293-75c7-aaba-5d84084f72a8"
"""The library's "Import pinned ontology modules"."""
OFFICES: Final = "019a0000-0000-7000-8000-000000000311"
PINS: Final = "019a0000-0000-7000-8000-000000000312"
PATH: Final = "src/offices.ttl"
OF: Final = "http://example.invalid/offices#"
TERMS: Final = f"""@prefix of: <{OF}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<http://example.invalid/offices> a owl:Ontology ; owl:versionInfo "{{release}}" .
of:Living a owl:Class ; rdfs:label "benefice"@en , "Pfründe"@de .
of:Office a owl:Class ; rdfs:label "office"@en , "Amt"@de .
of:hasOffice a owl:ObjectProperty ; rdfs:label "has office"@en , "hat Amt"@de .
of:canon a owl:NamedIndividual , of:Office ; rdfs:label "canon"@en , "Kanoniker"@de .
of:seniorCanon a owl:NamedIndividual , of:Office ;
    rdfs:label "senior canon"@en , "Seniorkanoniker"@de .
of:regularCanon a owl:NamedIndividual , of:Office ;
    rdfs:label "regular canon"@en , "Regularkanoniker"@de .
of:Canonry a owl:Class ; rdfs:label "canonry"@en , "Kanonikat"@de ;
    owl:equivalentClass [ a owl:Class ; owl:intersectionOf ( of:Living {{office}} ) ] .
"""
CANON: Final = "[ a owl:Restriction ; owl:onProperty of:hasOffice ; owl:hasValue of:canon ]"


def _widened(*offices: str) -> str:
    members = " ".join(f"of:{office}" for office in offices)
    return (
        "[ a owl:Restriction ; owl:onProperty of:hasOffice ;"
        f" owl:someValuesFrom [ a owl:Class ; owl:oneOf ( {members} ) ] ]"
    )


def _release(release: str, office: str) -> str:
    return TERMS.format(release=release, office=office)


def _import(project: PinnedProject, title: str) -> tuple[str, str]:
    """A Run of the import on `main`, up to its review: the Run and its change set."""
    demo = project.demo
    thread = project.start(IMPORT, title, version="main")
    go_live(demo, thread)
    check_report(demo, thread)
    return thread, proposed_change_set(demo, thread)


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    with tempfile.TemporaryDirectory(prefix="dmw-walk-widening-") as folder:
        upstream = GitUpstream(Path(folder))
        remote = Path(upstream.remote).as_uri()
        first = _release("0.11.0", CANON)
        commit = str(upstream.commit("main", {PATH: first.encode()}))
        pins: JsonValue = {
            "description": "The fictional offices team's module.",
            "modules": [upstream_pin(OFFICES, remote, commit, PATH, first)],
        }
        pin_upstream_modules(project, PINS, pins, {OFFICES: first}, module_name="Offices")
        older = demo.latest().split("@", 1)[1]
        canonry = f"<urn:dmw:entity:prebend> <{RDF_TYPE.value}> <{OF}Canonry> ."
        accepted_result(world, ada, (canonry,))
        with current_connector(world):
            senior = _release("0.12.0", _widened("canon", "seniorCanon"))
            upstream.commit("main", {PATH: senior.encode()})
            merged, change_set = _import(project, "Import the offices module 0.12.0")
            merge_in_review(demo, merged, change_set, "Senior canons hold canonries too.")
            completed(demo, merged)
            widened = _widened("canon", "seniorCanon", "regularCanon")
            upstream.commit("main", {PATH: _release("0.13.0", widened).encode()})
            review, _ = _import(project, "Import the offices module 0.13.0")
            waiting_step(demo, review)
        demo.post(f"/threads/{review}/detach", None, status=200)
    pages = {
        "merged": f"/threads/{merged}",
        "review": f"/threads/{review}",
        "older": f"/data-model/{older}/overview",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, local_upstreams=True))
