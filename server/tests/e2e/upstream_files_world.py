"""Pinned files beside a module: a guide and a worked example follow their upstream file, for
the walk of one import that proposes both (M6, built provisionally 2026-12-03;
scripts/sandbox_runner/walks/upstream-files.json).

    python -m tests.e2e.upstream_files_world --sandbox-stage

The fictional petitions demo pins its ontology module, a new extraction guide and its worked
example to `main` of a fictional upstream repository on disk. Upstream then adds a rule to the
guide and a statement to the example, and leaves the module alone; one background check runs as
the server's loop does. The proposal waits in Reviews. Fictional people, texts, terms and
repository only.
"""

from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.api.resources import ApplicationResources
from dmw.api.upstream_follows import follow_upstream_modules
from dmw.content.public.project import FewShotExampleContent, read_item_file
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.api.threads_setup import build_api_world
from tests.e2e.acceptance_demo import seed_demo
from tests.e2e.acceptance_script import ONTOLOGY, example
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.version_overview_world import PINS, bound_pins
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.e2e.acceptance_demo import Demo

GUIDE: Final = "01a1c0de-0312-7000-8000-000000000312"
EXAMPLE: Final = "01a1c0de-0312-7000-8000-000000000313"
PATHS: Final = {
    ONTOLOGY: "src/petitions-core.ttl",
    GUIDE: "src/guide/extraction.md",
    EXAMPLE: "src/mockup/ortwin.ttl",
}
GUIDE_TEXT: Final = (
    "# Extraction guide for the fictional petitions\n\n"
    "## Rule 1: the petitioner\n\nThe person the entry names first petitions, unless the head "
    "says otherwise.\n"
)
RULE_TWO: Final = (
    "\n## Rule 2: (supplic.) names the supplicant\n\nA name before “(supplic.)” in the head is "
    "the supplicant, who petitions for the person the entry is about.\n"
)
SUPPLICANT: Final = '\npd:ortwin pet:hasName "Ortwin Fabelmann (supplic.)" .\n'


def _guide() -> JsonValue:
    return {
        "kind": "artifact",
        "name": "Extraction guide",
        "description": "How an extraction reads a petition: the upstream guide, followed.",
        "media_type": "text/markdown",
        "schema": "markdown",
        "derived_from": [],
        "content": GUIDE_TEXT,
    }


def _pins(
    repository: str, commit: str, files: dict[str, str], stored: dict[str, bytes]
) -> JsonValue:
    """The pins an import writes, one per file: the source file's hash and the stored item's."""
    return {
        "kind": "artifact",
        "name": "Upstream files",
        "description": "Where the petitions module, guide and example come from: a fictional "
        "upstream repository.",
        "media_type": "application/json",
        "schema": "dmw-upstream-modules/1",
        "derived_from": [],
        "content": {
            "modules": [
                {
                    "module": item,
                    "repository": repository,
                    "commit": commit,
                    "path": path,
                    "sha256": hashlib.sha256(files[item].encode()).hexdigest(),
                    "ref": "main",
                    "item_sha256": hashlib.sha256(stored[item]).hexdigest(),
                }
                for item, path in PATHS.items()
            ]
        },
    }


def _held(demo: Demo) -> tuple[dict[str, str], dict[str, bytes]]:
    """Each pinned item's file as upstream holds it, and as DMW stores it."""
    stored = {item: demo.api.item_file(demo.reference(item)) for item in PATHS}
    module = read_item_file(stored[ONTOLOGY]).content
    held = read_item_file(stored[EXAMPLE]).content
    assert isinstance(held, FewShotExampleContent)
    turtle = getattr(module, "turtle", None)
    assert isinstance(turtle, str)
    return {ONTOLOGY: turtle, GUIDE: GUIDE_TEXT, EXAMPLE: held.output_turtle}, stored


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    demo = seed_demo(world)
    ada = administrator(world)
    added = demo.api.propose_change_set(
        demo.project_id,
        "Add the extraction guide and its worked example",
        [
            {"operation": "create", "item_id": GUIDE, "content": _guide()},
            {"operation": "create", "item_id": EXAMPLE, "content": example(consistent=True)},
        ],
    )
    merge_loader_change_set(demo.api, added.change_set.change_set_id, "Guide and example.")
    files, stored = _held(demo)
    with tempfile.TemporaryDirectory(prefix="dmw-walk-upstream-files-") as folder:
        upstream = GitUpstream(Path(folder))
        repository = Path(upstream.remote).as_uri()
        tree = {PATHS[item]: text.encode() for item, text in files.items()}
        first = str(upstream.commit("main", tree))
        pinned = demo.api.propose_change_set(
            demo.project_id,
            "Pin the module, the guide and the example to upstream main",
            [
                {
                    "operation": "create",
                    "item_id": PINS,
                    "content": _pins(repository, first, files, stored),
                },
                bound_pins(demo),
            ],
        )
        merge_loader_change_set(demo.api, pinned.change_set.change_set_id, "Pinned for the walk.")
        upstream.commit(
            "main",
            {
                PATHS[GUIDE]: (GUIDE_TEXT + RULE_TWO).encode(),
                PATHS[EXAMPLE]: (files[EXAMPLE] + SUPPLICANT).encode(),
            },
        )
        resources = client.app_state["application_resources"]
        assert isinstance(resources, ApplicationResources)
        assert client.portal is not None
        (proposal,) = client.portal.call(
            follow_upstream_modules, resources.accounts, resources.content
        )
    proposed = {str(item.item_id): item.new for item in proposal.diff.items}
    assert set(proposed) == {GUIDE, EXAMPLE, PINS}, "the module is unchanged upstream"
    pages = {
        "review": f"/reviews/{proposal.record.change_set_id}",
        "reviews": "/reviews",
        "example": f"/reviews/{proposal.record.change_set_id}?unit=item%3A{EXAMPLE}",
        "guide": f"/items/{quote(str(proposed[GUIDE]), safe='@')}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the review
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, local_upstreams=True))
