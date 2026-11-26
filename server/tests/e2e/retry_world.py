"""A fictional Run whose step a person ran by hand with a value of their own, and which failed,
for the walk of Try again after a reload (the retry-basis package of #230/#231, the
orchestrator's brief of 25 Nov; built provisionally, awaiting acceptance), staged for
`just sandbox walk`.

    python -m tests.e2e.retry_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM: the one-step Workflow of
`run_inputs_world` whose step asks for a focus the start does not give, started with "Stop
before agent steps" on. Its host runs the step by hand with the focus "places", and the agent
turn fails. Staging checks that the step's plan shows "places", prints the Run's page and leaves
the administrator and that page to the walk (`tests/e2e/sandbox_seed.py`). Fictional people
and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.run_inputs_world import _publish_choosing, _started
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

FOCUS: Final = "places"


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    workflow, version = _publish_choosing(client, world)
    with connected_connector(world) as connector:
        thread_id = _started(
            client, world, "Annotate entry 1/1, run by hand", workflow, version, filled=False
        )
        _ok(
            client.post(
                f"/api/threads/{thread_id}/turns",
                json={
                    "kind": "step",
                    "step_key": "annotate",
                    "input_values": {"focus": FOCUS},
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
    assert focus["value"] == FOCUS, focus
    pages = {"failed": f"/threads/{thread_id}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": administrator(world)}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
