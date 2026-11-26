"""Runs that must not get stuck, for the sandbox's walk of the run-recovery package (usability
audit A3-1, A3-3, A3-11; the orchestrator's brief of 26 Nov), staged for `just sandbox walk`.

    python -m tests.e2e.run_recovery_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM:
- "person": a Run whose person step needs a note that nothing gives it, so the person enters it;
- "reply": a Run without a Workflow whose reply to the host's question failed after it may have
  reached the provider, so it is never sent again on its own, and Try again sends it.
The stage's administrator, Ada Fictional, hosts both. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.run_actions_world import _started
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.skip_states_world import _ChangeSet, _workflow
from tests.support import facts_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

NOTE_STEP: dict[str, JsonValue] = {
    "kind": "step",
    "definition": {
        "kind": "human",
        "name": "Note the context",
        "description": "A participant notes what the fictional entry is about.",
        "instructions": "Read the note and confirm it.",
        "inputs": {"note": {"accepts": ["text"], "required": True}},
        "response": {"kind": "text"},
    },
}


def _person_run(client: TestClient, world: ApiWorld) -> str:
    change_set = _ChangeSet(client, world)
    step = change_set.create("step", NOTE_STEP)
    content = _workflow("Note the context", [("note", step, {})])
    assert isinstance(content, dict)
    # The start may give the note; this Run's start did not, so the person step asks for it.
    content["declared_inputs"] = [
        {
            "name": "note",
            "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
            "required": True,
            "label": "Note",
            "description": "What the fictional entry is about.",
            "destination": "note.note",
        }
    ]
    workflow = change_set.create("workflow", content)
    return _started(
        client,
        world,
        key="person",
        title="A person step waiting for its note",
        workflow=workflow,
        version=change_set.version(),
    )


def _failed_reply(client: TestClient, world: ApiWorld) -> str:
    """A free Run, attached; the host asks; the reply fails after it may have reached the
    provider. It stays attached, so its host may try again (the turn then waits for the PC)."""
    facts = facts_of(world.thread_body)
    started = _ok(
        client.post(
            f"/api/projects/{world.project_id}/threads",
            json={
                "title": "A reply that failed",
                "workflow": None,
                "bindings": facts["bindings"],
                "settings": facts["settings"],
                "client_request_id": "start-reply",
            },
            headers=world.headers,
        ),
        201,
    )
    thread_id = str(started["thread_id"])
    with connected_connector(world) as connector:
        _ok(
            client.post(
                f"/api/threads/{thread_id}/attach",
                json={"connector_id": world.connector_id},
                headers=world.headers,
            )
        )
        _ok(
            client.post(
                f"/api/threads/{thread_id}/messages",
                json={
                    "text": "Which places does the fictional entry name?",
                    "mentions": [],
                    "client_message_id": "ask-places",
                },
                headers=world.headers,
            ),
            201,
        )
        start = receive_until(connector, "turn.start")["payload"]
        assert isinstance(start, dict)
        accept_turn(connector, start)
        failed = finished_payload(
            str(start["turn_id"]), outcome="failed", provider_contact="possible"
        )
        connector.send_text(message("turn.finished", failed))
        receive_until(connector, "turn.finished.ack")
    return thread_id


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    client.cookies.clear()
    pages = {
        "person": f"/threads/{_person_run(client, world)}",
        "reply": f"/threads/{_failed_reply(client, world)}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
