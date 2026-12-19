"""An upstream release that removes a class the project's document view names, for the walk of its
import's review (#283; 18 Dec: an import's merge failed on the view profile after its checks had
passed; scripts/sandbox_runner/walks/import-view-update.json).

    python -m tests.e2e.import_view_update_world --sandbox-stage

The project pins a fictional monastic module to `main` of a fictional upstream repository on
disk and binds a document view that names the module's classes `monk` and `proxy`. Upstream then
releases 2.0.0 without `proxy`. A Run of the library's "Import pinned upstream files" waits at its
review, with the fake connector and no LLM, for the walk to update the view in the import's own
change set and merge. The module is named "Monastic 1.0.0", as a name with a release once was:
the import's name says none, and the data model page says the file's version beside it. Ada
Fictional administers the project and hosts the Run. Fictional people,
texts, terms and repository only.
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
from tests.e2e.acceptance_demo import as_object
from tests.e2e.import_major_release_world import _import
from tests.e2e.library_project import (
    current_connector,
    pin_upstream_modules,
    pinned_project,
    upstream_pin,
)
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.source_control.git_harness import GitUpstream
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.e2e.library_project import PinnedProject

MONASTIC: Final = "019a0000-0000-7000-8000-000000000331"
PINS: Final = "019a0000-0000-7000-8000-000000000332"
VIEW: Final = "019a0000-0000-7000-8000-000000000333"
PATH: Final = "src/monastic.ttl"
MO: Final = "http://example.invalid/monastic#"
HEADER: Final = f"""@prefix mo: <{MO}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<http://example.invalid/monastic> a owl:Ontology ; owl:versionInfo "{{release}}" .
mo:Monk a owl:Class ; rdfs:label "monk"@en , "Mönch"@de .
"""
PROXY: Final = 'mo:Proxy a owl:Class ; rdfs:label "proxy"@en , "Stellvertreter"@de .\n'


def _bind_view(project: PinnedProject) -> None:
    """A curator adds the document view and binds it to `abox_view`."""
    demo = project.demo
    (reference,) = (
        str(at(item, "reference"))
        for item in each(demo.get(f"/projects/{demo.project_id}/content/items"), "items")
        if at(item, "name") == "Fictional bindings"
    )
    bindings = as_object(at(demo.get(f"/content/items/{reference}"), "definition"))
    roles = {**as_object(at(bindings, "content", "roles")), "abox_view": VIEW}
    view: JsonValue = {
        "kind": "artifact",
        "name": "Monastic document view",
        "description": "How the fictional abbey's records read.",
        "derived_from": [],
        "media_type": "application/json",
        "schema": "dmw-abox-view/1",
        "content": {"evidence": {"classes": [f"{MO}Monk", f"{MO}Proxy"]}},
    }
    merge_reviewed(
        demo.world,
        "Bind the monastic document view",
        [
            {"operation": "create", "item_id": VIEW, "content": view},
            {
                "operation": "replace",
                "item_id": reference.split("@", 1)[0],
                "content": {
                    **bindings,
                    "content": {**as_object(bindings["content"]), "roles": roles},
                },
            },
        ],
    )


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    project = pinned_project(world, seed_library(world))
    demo = project.demo
    with tempfile.TemporaryDirectory(prefix="dmw-walk-view-update-") as folder:
        upstream = GitUpstream(Path(folder))
        remote = Path(upstream.remote).as_uri()
        first = HEADER.format(release="1.0.0") + PROXY
        commit = str(upstream.commit("main", {PATH: first.encode()}))
        pins: JsonValue = {
            "description": "The fictional monastic team's module.",
            "modules": [upstream_pin(MONASTIC, remote, commit, PATH, first)],
        }
        pin_upstream_modules(project, PINS, pins, {MONASTIC: first}, module_name="Monastic 1.0.0")
        _bind_view(project)
        upstream.commit("main", {PATH: HEADER.format(release="2.0.0").encode()})
        with current_connector(world):
            waiting = _import(project, "Import the monastic module 2.0.0")
        demo.post(f"/threads/{waiting}/detach", None, status=200)
    pages = {"waiting": f"/threads/{waiting}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, local_upstreams=True))
