"""The version overview's world for `just sandbox walk` (issue #247; the walk in
scripts/sandbox_runner/walks/version-overview.json): the fictional petitions demo, whose
ontology module two merged change sets pin to a fictional upstream file and release, first as
0.1.0, then as 0.2.0 at a later upstream commit; then an extraction Run on the newest version,
so its basis line opens the overview of a version with a pin and a version before it.

    python -m tests.e2e.version_overview_world --sandbox-stage

Fictional people, texts, repository and commits only; no LLM (the fake connector answers).
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, ProjectBindings
from dmw.content.public.project import read_item_file
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.api.library_extraction import connected_connector, prepare
from tests.api.threads_setup import build_api_world
from tests.e2e.acceptance_demo import attach, seed_demo, start_run, waiting_step
from tests.e2e.acceptance_script import ONTOLOGY
from tests.e2e.extraction_script import EXTRACTION_WORKFLOW, extract_instance_data
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.e2e.acceptance_demo import Demo

PINS: Final = "01a1c0de-0247-7000-8000-000000000247"
"""The pins artifact's item ID, fictional."""
BINDINGS: Final = "01a1c0de-0247-7000-8000-000000000248"
ONTOLOGY_IRI: Final = "http://example.invalid/petitions"
REPOSITORY: Final = "https://github.com/valdoria-fictional/petitions-ontology"
"""Fictional, on GitHub's host, so the import's line can be pasted in GitHub's forms."""
FIRST_COMMIT: Final = "1" * 40
SECOND_COMMIT: Final = "2" * 40


def _release(demo: Demo, release: str, previous: str | None) -> JsonValue:
    """The module names its release in its own file, as an upstream owner writes it."""
    line = f'<{ONTOLOGY_IRI}> <http://www.w3.org/2002/07/owl#versionInfo> "{{}}" .\n'
    return {
        "operation": "patch_rdf",
        "kind": "ontology_module",
        "item_id": ONTOLOGY,
        "based_on": demo.reference(ONTOLOGY).split("@", 1)[1],
        "add_turtle": line.format(release),
        "remove_turtle": "" if previous is None else line.format(previous),
    }


def _pins(commit: str) -> JsonValue:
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
                    "repository": REPOSITORY,
                    "commit": commit,
                    "path": "src/petitions-core.ttl",
                    "sha256": commit[0] * 64,
                    "licence": "CC0 1.0",
                    "ref": "main",
                }
            ]
        },
    }


def bound_pins(demo: Demo) -> JsonValue:
    """The edit that binds the pins to `upstream_modules`: the project's bindings artifact with
    the role added, or, as in the fictional demo, which binds nothing yet, a new one."""
    for entry in demo.api.items(demo.project_id, demo.latest().split("@")[1]):
        if entry.kind != "artifact":
            continue
        content = read_item_file(demo.api.item_file(entry.reference)).content
        if isinstance(content, ArtifactContent) and content.schema_name == BINDINGS_SCHEMA:
            bindings = ProjectBindings.model_validate(content.content)
            roles = {**bindings.roles, "upstream_modules": PINS}
            updated = bindings.model_copy(update={"roles": roles}).model_dump(mode="json")
            return {
                "operation": "replace",
                "item_id": entry.item_id,
                "based_on": entry.reference.split("@", 1)[1],
                "content": content.model_copy(update={"content": updated}).model_dump(
                    mode="json", by_alias=True
                ),
            }
    return {
        "operation": "create",
        "item_id": BINDINGS,
        "content": {
            "kind": "artifact",
            "name": "Petitions bindings",
            "description": "Binds the pins of the petitions module.",
            "media_type": "application/json",
            "schema": BINDINGS_SCHEMA,
            "derived_from": [],
            "content": {"module": "project", "roles": {"upstream_modules": PINS}},
        },
    }


def _merged(demo: Demo, title: str, edits: list[JsonValue]) -> None:
    proposed = demo.api.propose_change_set(demo.project_id, title, edits)
    reason = f"{title}, for the version overview's walk."
    merge_loader_change_set(demo.api, proposed.change_set.change_set_id, reason)


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    demo = seed_demo(world)
    ada = administrator(world)
    _merged(
        demo,
        "Pin the petitions module, release 0.1.0",
        [
            {"operation": "create", "item_id": PINS, "content": _pins(FIRST_COMMIT)},
            bound_pins(demo),
            _release(demo, "0.1.0", None),
        ],
    )
    pins = demo.reference(PINS).split("@", 1)[1]
    _merged(
        demo,
        "Take the petitions module's release 0.2.0",
        [
            {
                "operation": "replace",
                "item_id": PINS,
                "based_on": pins,
                "content": _pins(SECOND_COMMIT),
            },
            _release(demo, "0.2.0", "0.1.0"),
        ],
    )
    with connected_connector(world) as connector:
        extraction = start_run(demo, demo.reference(EXTRACTION_WORKFLOW), "Extract Ortwin's entry")
        prepare(connector, attach(demo, extraction, connector))
        extract_instance_data(demo, connector, demo.next_start(connector))
        assert at(waiting_step(demo, extraction), "step_key") == "review_extraction"
    demo.post(f"/threads/{extraction}/detach", None, status=200)
    listed = demo.get(f"/projects/{demo.project_id}/knowledge-data/extractions")
    (result,) = (
        str(at(item, "source"))
        for item in each(listed, "items")
        if str(at(item, "source")).startswith(f"{extraction}#")
    )
    thread, entry = result.split("#")
    pages = {
        "extraction": f"/threads/{extraction}",
        "result": f"/data-model/instances/{thread}/{entry}",
        "data-model": "/data-model",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
