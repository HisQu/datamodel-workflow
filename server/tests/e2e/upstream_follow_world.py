"""A pinned module whose upstream branch moved on, for the walk of the background proposal
(design: Daniel's ontology loop, gap 4; scripts/sandbox_runner/walks/upstream-follow.json).

    python -m tests.e2e.upstream_follow_world --sandbox-stage

The fictional petitions demo pins its ontology module to `main` of a fictional upstream
repository on disk; upstream then adds a class, and one background check runs as the server's
loop does. The proposal waits in Reviews; nobody merged it. Fictional people, texts, terms
and repository only.
"""

from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.api.resources import ApplicationResources
from dmw.api.upstream_follows import follow_upstream_modules
from dmw.content.public.project import OntologyModuleContent, read_item_file
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.api.threads_setup import build_api_world
from tests.e2e.acceptance_demo import seed_demo
from tests.e2e.acceptance_script import ONTOLOGY
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.version_overview_world import PINS, bound_pins
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

PATH: Final = "src/petitions-core.ttl"
APPEAL: Final = (
    "<http://example.invalid/petitions#Appeal> a <http://www.w3.org/2002/07/owl#Class> ;\n"
    '    <http://www.w3.org/2000/01/rdf-schema#label> "appeal"@en , "Berufung"@de .\n'
)


def _pins(repository: str, commit: str, text: str, stored: bytes) -> JsonValue:
    """The pins an import writes: the source file's hash and the stored item's."""
    return {
        "kind": "artifact",
        "name": "Upstream ontology modules",
        "description": "Where the petitions module comes from: a fictional upstream repository.",
        "media_type": "application/json",
        "schema": "dmw-upstream-modules/1",
        "derived_from": [],
        "content": {
            "modules": [
                {
                    "module": ONTOLOGY,
                    "repository": repository,
                    "commit": commit,
                    "path": PATH,
                    "sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "ref": "main",
                    "item_sha256": hashlib.sha256(stored).hexdigest(),
                }
            ]
        },
    }


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    demo = seed_demo(world)
    ada = administrator(world)
    stored = demo.api.item_file(demo.reference(ONTOLOGY))
    module = read_item_file(stored).content
    assert isinstance(module, OntologyModuleContent)
    with tempfile.TemporaryDirectory(prefix="dmw-walk-upstream-") as folder:
        upstream = GitUpstream(Path(folder))
        repository = Path(upstream.remote).as_uri()
        first = str(upstream.commit("main", {PATH: module.turtle.encode()}))
        proposed = demo.api.propose_change_set(
            demo.project_id,
            "Pin the petitions module to its upstream main branch",
            [
                {
                    "operation": "create",
                    "item_id": PINS,
                    "content": _pins(repository, first, module.turtle, stored),
                },
                bound_pins(demo),
            ],
        )
        merge_loader_change_set(
            demo.api, proposed.change_set.change_set_id, "Pinned for the upstream walk."
        )
        upstream.commit("main", {PATH: (module.turtle + APPEAL).encode()})
        resources = client.app_state["application_resources"]
        assert isinstance(resources, ApplicationResources)
        assert client.portal is not None
        (proposal,) = client.portal.call(
            follow_upstream_modules, resources.accounts, resources.content
        )
    pages = {"review": f"/reviews/{proposal.record.change_set_id}", "reviews": "/reviews"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the review
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, local_upstreams=True))
