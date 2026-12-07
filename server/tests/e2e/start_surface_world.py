"""Three fictional vitae, each a head and its regests, for the walk of the one start surface
(#258 and SB-21 under F31, the orchestrator's brief of 7 Dec), staged for `just sandbox walk`.

    python -m tests.e2e.start_surface_world --sandbox-stage

Stages, through every real module and with no LLM, the regest start world's vita and its
one-step Workflow, and two more vitae in the same corpus. The page `start` is the preparation
of a Run of that Workflow with nothing chosen yet, as "Run this Workflow" opens it: the walk
narrows one vita to its second regest there, then prepares the Workflow on three vitae as a batch.
With no PC online, Start waits for an LLM: the starts themselves are `RunPreparation.test.ts`'s.
Ada Fictional administers the project. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import urlencode

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.regest_start_world import VITA
from tests.e2e.run_inputs_world import _publish_choosing
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import facts_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

MORE_VITAE: Final = (
    ("1/2", "Berta Fabelfrau, nun of Nirgendwo.\n1. Asks for a dispensation; granted."),
    (
        "1/3",
        "Kuno Fabelsohn, scholar of Irgendwo.\n1. Asks for a canonry in Sonstwo.\n2. Resigns it.",
    ),
)


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, entry=VITA)
    workflow, _version = _publish_choosing(client, world, scope="selection", merged=True)
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    corpus_id = str(bindings["corpus_version"]).split("@")[0]
    _ok(
        client.post(
            f"/api/corpora/{corpus_id}/imports",
            json={
                "mode": "upsert",
                "expected_version": None,
                "segmentation": None,
                "documents": [
                    {"key": key, "text": text, "metadata": {}} for key, text in MORE_VITAE
                ],
            },
            headers=world.headers,
        )
    )
    intent: dict[str, JsonValue] = {
        "kind": "run",
        "projectId": world.project_id,
        "returnTo": None,
        "workflow": workflow,
        "entries": [],
        "corpusVersion": None,
    }
    pages = {
        f"start-{request}": "/threads/new?"
        + urlencode({"intent": compact_json_text(intent), "request": f"walk-{request}"})
        for request in ("regest", "batch", "regest-360", "batch-360")
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": administrator(world)}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
