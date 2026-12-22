"""Imported ontologies a project does not hold, for the walk of the data model page's warning and
its way to add one (C-B34; content D-8, IM-RULES P-B;
scripts/sandbox_runner/walks/missing-imports.json).

    python -m tests.e2e.missing_imports_world --sandbox-stage

"Fictional project" pins a fictional offices module to `main` of a fictional upstream repository
on disk; the module imports a fictional places ontology that the same repository holds as a file
of its own, which the project does not hold. The library's import Run that pins that file as a
module waits at its review, so a walk merges it and sees the module's line go. "Fictional project
without pins" holds a module that imports the same ontology and follows no repository. Ada
Fictional administers both; Rita Lesefeld reads the first. Fictional people, terms and
repository only.
"""

from __future__ import annotations

import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.accounts import ProjectRole
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.library_extraction import merge_reviewed, seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.acceptance_demo import go_live, proposed_change_set, waiting_step
from tests.e2e.acceptance_script import check_report
from tests.e2e.library_project import (
    current_connector,
    pin_upstream_modules,
    pinned_project,
    upstream_pin,
)
from tests.e2e.sandbox_cast import RITA
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
)
from tests.seeding.in_process import TestClientTransport
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

IMPORT: Final = "01a15b43-5293-75c7-aaba-5d84084f72a8"
"""The library's "Import pinned upstream files"."""
OFFICES: Final = "019a0000-0000-7000-8000-000000000321"
PINS: Final = "019a0000-0000-7000-8000-000000000322"
OFFICES_PATH: Final = "src/offices.ttl"
PLACES_PATH: Final = "src/places.ttl"
PLACES: Final = "http://example.invalid/places"
OFFICES_TERMS: Final = f"""@prefix of: <http://example.invalid/offices#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<http://example.invalid/offices> a owl:Ontology ; owl:versionInfo "0.4.0" ; owl:imports <{PLACES}> .
of:Office a owl:Class ; rdfs:label "office"@en , "Amt"@de .
"""
PLACES_TERMS: Final = f"""@prefix pl: <{PLACES}#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<{PLACES}> a owl:Ontology ; owl:versionInfo "1.0.0" .
pl:Place a owl:Class ; rdfs:label "place"@en , "Ort"@de .
"""


def _without_pins(first: ApiWorld) -> str:
    """The second project, holding a module that imports the places ontology and pinning nothing:
    the administrator's, merged by her as in the first (`build_api_world` makes one world only)."""
    named = {"name": "Fictional project without pins"}
    project = _ok(first.client.post("/api/projects", json=named, headers=first.headers), 201)
    world = replace(first, project_id=str(project["id"]))
    module: JsonValue = {
        "operation": "create",
        "content": {"kind": "ontology_module", "name": "Offices", "turtle": OFFICES_TERMS},
    }
    merge_reviewed(world, "The fictional offices module", [module])
    return world.project_id


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    admin = signed_in(DmwApiClient(TestClientTransport(client)), ada)
    rita = approved_member(admin, RITA, Membership(demo.project_id, ProjectRole.READER))
    client.cookies.clear()
    with tempfile.TemporaryDirectory(prefix="dmw-walk-missing-imports-") as folder:
        upstream = GitUpstream(Path(folder))
        remote = Path(upstream.remote).as_uri()
        files = {OFFICES_PATH: OFFICES_TERMS.encode(), PLACES_PATH: PLACES_TERMS.encode()}
        commit = str(upstream.commit("main", files))
        pins: JsonValue = {
            "description": "The fictional offices team's module.",
            "modules": [upstream_pin(OFFICES, remote, commit, OFFICES_PATH, OFFICES_TERMS)],
        }
        pin_upstream_modules(project, PINS, pins, {OFFICES: OFFICES_TERMS}, module_name="Offices")
        with current_connector(world):
            title = "Add the places ontology as a module"
            review = project.start(IMPORT, title, version="main", add=f"{PLACES_PATH} as module")
            go_live(demo, review)
            check_report(demo, review)
            proposed_change_set(demo, review)
            waiting_step(demo, review)
        demo.post(f"/threads/{review}/detach", None, status=200)
    unpinned = _without_pins(world)
    pages = {
        "data-model": f"/p/{demo.project_id}/data-model",
        "review": f"/threads/{review}",
        "unpinned": f"/p/{unpinned}/data-model",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the places
    return Seed({"administrator": ada, "reader": rita}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, local_upstreams=True))
