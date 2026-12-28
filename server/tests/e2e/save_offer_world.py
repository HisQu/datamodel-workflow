"""Two finished Runs for the walk of "Create a process schema from this Run" (reviews.md R-8),
staged for `just sandbox walk`:

    python -m tests.e2e.save_offer_world --sandbox-stage

- "tool-run": its one step ran the built-in checks: a tool step's run is no step a save takes;
- "agent-run": its agent's turn marked a Person and a Place and finished.
Ada Fictional administers the project and hosts both. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from tests.api.routes.threads.test_requested_builtin_turns import _checks_on_request, _run
from tests.api.threads_setup import build_api_world, connected_connector
from tests.e2e.run_actions_world import _annotated, _started
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from tests.api.threads_setup import ApiWorld


def checked_run(world: ApiWorld) -> str:
    """A Run whose one step, a built-in tool's, completed."""
    workflow, version = _checks_on_request(world)
    thread_id = _started(
        world.client, world, key="checks", title="Check once", workflow=workflow, version=version
    )
    assert _run(world, thread_id, "checks", "run-the-checks") is not None
    return thread_id


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    tool_run = checked_run(world)
    with connected_connector(world) as connector:
        agent_run = _annotated(world, connector)
    return Seed(
        {"administrator": administrator(world)},
        {"tool-run": f"/threads/{tool_run}", "agent-run": f"/threads/{agent_run}"},
    )


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
