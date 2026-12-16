"""A major upstream release that a stored example contradicts, for the walk of its import's
review (reviews.md R-3; Johannes, 16 Dec 18:50: "The ontology import is blocked for daniel and
it doesnt make sense"; scripts/sandbox_runner/walks/import-major-release.json).

    python -m tests.e2e.import_major_release_world --sandbox-stage

The project pins a fictional monastic module to `main` of a fictional upstream repository on
disk, and keeps a worked example of its own that makes Gerold a monk and a lay brother. Upstream
then releases 2.0.0, which says no monk is a lay brother. Two Runs of the library's "Import
pinned upstream files" wait at their reviews, with the fake connector and no LLM:
- `blocked`: the plain import, which the example's contradiction blocks;
- `retiring`: the same release with the example in the import's `retire`, as the blocked
  review's "Retire it with the import" prepares it. It is staged here because the upstream
  repository on disk is gone once staging ends, so a Run the walk starts could not read it.
Ada Fictional administers the project and hosts the Runs. Fictional people, texts, terms and
repository only.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import merge_reviewed, seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import build_api_world
from tests.e2e.acceptance_demo import go_live, proposed_change_set, waiting_step
from tests.e2e.acceptance_script import check_report
from tests.e2e.import_widening_world import IMPORT
from tests.e2e.library_project import (
    current_connector,
    pin_upstream_modules,
    pinned_project,
    upstream_pin,
)
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.e2e.library_project import PinnedProject

MONASTIC: Final = "019a0000-0000-7000-8000-000000000321"
PINS: Final = "019a0000-0000-7000-8000-000000000322"
EXAMPLE: Final = "019a0000-0000-7000-8000-000000000323"
PATH: Final = "src/monastic.ttl"
MO: Final = "http://example.invalid/monastic#"
TERMS: Final = f"""@prefix mo: <{MO}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<http://example.invalid/monastic> a owl:Ontology ; owl:versionInfo "{{release}}" .
mo:Monk a owl:Class ; rdfs:label "monk"@en , "Mönch"@de .
mo:LayBrother a owl:Class ; rdfs:label "lay brother"@en , "Laienbruder"@de .
"""
DISJOINT: Final = "mo:Monk owl:disjointWith mo:LayBrother .\n"
GEROLD: Final[dict[str, JsonValue]] = {
    "kind": "few_shot_example",
    "name": "Gerold of Sonstwo",
    "input_text": "Gerold, monk and lay brother of the fictional abbey of Sonstwo.",
    "source": None,
    "output_turtle": (
        f"@prefix mo: <{MO}> .\n"
        "<http://example.invalid/monastic/data/gerold> a mo:Monk , mo:LayBrother .\n"
    ),
    "notes": "",
    "tags": ["fictional"],
}


def _import(project: PinnedProject, title: str, **inputs: JsonValue) -> str:
    """A Run of the import on `main`, up to its review."""
    demo = project.demo
    thread = project.start(IMPORT, title, version="main", **inputs)
    go_live(demo, thread)
    check_report(demo, thread)
    proposed_change_set(demo, thread)
    waiting_step(demo, thread)
    return thread


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    with tempfile.TemporaryDirectory(prefix="dmw-walk-major-release-") as folder:
        upstream = GitUpstream(Path(folder))
        remote = Path(upstream.remote).as_uri()
        first = TERMS.format(release="1.0.0")
        commit = str(upstream.commit("main", {PATH: first.encode()}))
        pins: JsonValue = {
            "description": "The fictional monastic team's module.",
            "modules": [upstream_pin(MONASTIC, remote, commit, PATH, first)],
        }
        pin_upstream_modules(project, PINS, pins, {MONASTIC: first}, module_name="Monastic")
        merge_reviewed(
            world,
            "Gerold's worked example",
            [{"operation": "create", "item_id": EXAMPLE, "content": GEROLD}],
        )
        upstream.commit("main", {PATH: (TERMS.format(release="2.0.0") + DISJOINT).encode()})
        with current_connector(world):
            blocked = _import(project, "Import the monastic module 2.0.0")
            retiring = _import(
                project, "Import the monastic module 2.0.0, retiring Gerold", retire=EXAMPLE
            )
        for thread in (blocked, retiring):
            demo.post(f"/threads/{thread}/detach", None, status=200)
    pages = {"blocked": f"/threads/{blocked}", "retiring": f"/threads/{retiring}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, local_upstreams=True))
