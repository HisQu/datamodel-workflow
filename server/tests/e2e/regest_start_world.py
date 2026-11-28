"""A fictional vita with a head and two regests, for the walk of usable Run inputs (#104, #230,
the orchestrator's brief of 28 Nov), staged for `just sandbox walk`.

    python -m tests.e2e.regest_start_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM:
- `document`: the vita, whose second regest the walk opens and starts a Run from, so the Run reads
  that regest with its head and without the first;
- `failed`: a Run of the same one-step Workflow on that regest and its head, whose step asks for a
  focus: its host ran it with "people" and the attempt failed, so the walk can pick another focus
  afresh and see it kept through a second failed attempt.
The stage's administrator, Ada Fictional, hosts both. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.run_inputs_world import _publish_choosing
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import facts_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from tests.api.threads_setup import ApiWorld

VITA: Final = (
    "Ortwin Fabelmann, cleric of Nirgendwo.\n"
    "1. Asks for a benefice in Sonstwo; granted.\n"
    "2. Pays 30 fictional florins for the annates of Irgendwo."
)
FIRST_FOCUS: Final = "people"


def _stage(client: TestClient) -> Seed:
    world, document, thread_id = staged_runs(client)
    pages = {
        "document": f"/documents/{quote(document, safe='@')}",
        "failed": f"/threads/{thread_id}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": administrator(world)}, pages)


def staged_runs(client: TestClient) -> tuple[ApiWorld, str, str]:
    """The world, the vita's document reference, and the Run that failed once."""
    world = build_api_world(client, entry=VITA)
    facts = facts_of(world.thread_body)
    bindings, settings = facts["bindings"], facts["settings"]
    assert isinstance(bindings, dict)
    assert isinstance(settings, dict)
    document = str(bindings["subject"])
    workflow, version = _publish_choosing(client, world, scope="selection", merged=True)
    regest, head = f"{document}#subentry.2", f"{document}#head"
    with connected_connector(world) as connector:
        started = _ok(
            client.post(
                f"/api/projects/{world.project_id}/threads",
                json={
                    "title": "Annotate the second regest, run by hand",
                    "workflow": workflow,
                    "bindings": {
                        **bindings,
                        "content_version": version,
                        "subject": regest,
                        "selection": [regest, head],
                    },
                    "settings": {
                        **settings,
                        "stop_before_agent_steps": True,
                    },
                    "client_request_id": "start-regest",
                },
                headers=world.headers,
            ),
            201,
        )
        thread_id = str(started["thread_id"])
        _ok(
            client.post(
                f"/api/threads/{thread_id}/attach",
                json={"connector_id": world.connector_id},
                headers=world.headers,
            )
        )
        _ok(
            client.post(
                f"/api/threads/{thread_id}/turns",
                json={
                    "kind": "step",
                    "step_key": "annotate",
                    "input_values": {"focus": FIRST_FOCUS},
                    "client_request_id": "run-by-hand",
                },
                headers=world.headers,
            ),
            201,
        )
        start = receive_until(connector, "turn.start")["payload"]
        assert isinstance(start, dict)
        accept_turn(connector, start)
        connector.send_text(
            message("turn.finished", finished_payload(str(start["turn_id"]), outcome="failed"))
        )
        receive_until(connector, "turn.finished.ack")
    read = client.post(f"/api/threads/{thread_id}/step-plans", json={}, headers=world.headers)
    assert read.status_code == 200, read.text
    (plan,) = read.json()
    (focus,) = (item for item in plan["inputs"] if item["name"] == "focus")
    assert focus["value"] == FIRST_FOCUS, focus
    return world, document, thread_id


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
