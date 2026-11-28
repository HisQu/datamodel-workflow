"""A Run that went live with the settings its host chose, for the sandbox's walk of the one
stored event (Johannes, 26 Nov 2026, 10:50): the Run's log shows one entry for both.

    python -m tests.e2e.hosting_event_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM: "chosen", a saved Run of
an on-request Workflow its host, Ada Fictional, puts live on her PC with a chosen file access.
Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import _ok, build_api_world, connected_connector
from tests.e2e.run_actions_world import _last_entry, _on_request, _started
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import facts_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    workflow, version = _on_request(client, world)
    chosen = _started(
        client, world, key="chosen", title="Go live as chosen", workflow=workflow, version=version
    )
    settings = facts_of(world.thread_body)["settings"]
    with connected_connector(world):
        _ok(
            client.post(
                f"/api/threads/{chosen}/attach",
                json={
                    "connector_id": world.connector_id,
                    "settings": settings,
                    "expected_last_entry_number": _last_entry(client, world, chosen),
                },
                headers=world.headers,
            )
        )
        _ok(client.post(f"/api/threads/{chosen}/detach", headers=world.headers))
    pages = {"chosen": f"/threads/{chosen}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
