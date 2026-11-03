"""A fictional Run stopped before its agent step, for the screenshots of F148, F149 and O4,
staged for `just sandbox walk`.

    python -m tests.e2e.run_inputs_world --sandbox-stage

Stages, into the database `DMW_LOCAL_CONFIGURATION_FILE` names, through every real module and a
fake connector, with no LLM: the one-step annotation Workflow of the API world, started again as
`stopped`, with "Stop before agent steps" on and its host's connector attached, so its agent step
waits for Run with what it will send (O4). Staging checks that the step waits and that its prompt
parts are filled, prints the Run's pages and leaves the administrator and those pages to the walk
(`tests/e2e/sandbox_seed.py`). Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import _ok, build_api_world, connected_connector
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, facts_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    facts = facts_of(world.thread_body)
    settings = facts["settings"]
    assert isinstance(settings, dict)
    workflow = at(facts, "projection", "workflow", "reference")
    with connected_connector(world):
        stopped = _ok(
            client.post(
                f"/api/projects/{world.project_id}/threads",
                json={
                    "title": "Annotate entry 1/1, step by step",
                    "workflow": workflow,
                    "bindings": facts["bindings"],
                    "settings": {**settings, "stop_before_agent_steps": True},
                    "client_request_id": "start-stopped",
                },
                headers=world.headers,
            ),
            201,
        )
        thread_id = str(stopped["thread_id"])
        _ok(
            client.post(
                f"/api/threads/{thread_id}/attach",
                json={"connector_id": world.connector_id},
                headers=world.headers,
            )
        )
        current = at(
            _ok(client.get(f"/api/threads/{thread_id}", headers=world.headers)),
            "facts",
            "projection",
            "current_step",
        )
        assert at(current, "display_state") == "ready", current
        parts = _ok(
            client.post(
                f"/api/threads/{thread_id}/prompt-parts",
                json={"step_key": "annotate"},
                headers=world.headers,
            )
        )
        assert parts["prompt"] is not None, parts
    pages = {"stopped": f"/threads/{thread_id}", "stopped-graph": f"/threads/{thread_id}/graph"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": administrator(world)}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
