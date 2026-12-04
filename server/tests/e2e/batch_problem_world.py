"""A batch whose one item failed, for the walk of package 15 (problems kept whole, M1-4 and D-4),
staged for `just sandbox walk`.

    python -m tests.e2e.batch_problem_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM, a batch over the world's
one entry whose child's agent turn fails with `agent_failed` at a usage limit: the reset time
and the agent's own words, which hold a fictional key, reach the item whole, the key redacted
("batch"). The stage's administrator, Ada Fictional, hosts it. Fictional people and texts only.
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
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.skip_states_world import _ChangeSet, _workflow, items_until
from tests.support import at, facts_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

AGENT_WORDS: Final = (
    "You've hit your usage limit for key sk-proj-F1ct10nalKeyF1ct10nalKey. "
    "Upgrade to Pro, or try again at 4:00 PM."
)


def _usage_limit(turn_id: str) -> dict[str, JsonValue]:
    """A failed turn as a connector of this release reports a usage limit."""
    return {
        **finished_payload(turn_id, outcome="failed"),
        "problem": {
            "type": "urn:dmw:error:agent_failed",
            "title": "Agent failed",
            "status": 502,
            "detail": "The LLM account the agent uses reached a usage or rate limit.",
            "instance": f"urn:dmw:connector-message:{turn_id}",
            "code": "agent_failed",
            "request_id": turn_id,
            "details": {
                "reason": "usage_limit",
                "limit": "usage",
                "resets_at": "2026-12-03T15:00:00Z",
                "agent_id": "fake",
                "agent_message": AGENT_WORDS,
            },
        },
    }


def _failed_batch(world: ApiWorld, connector: WebSocketTestSession, workflow: str) -> str:
    facts = facts_of(world.thread_body)
    bindings = facts["bindings"]
    assert isinstance(bindings, dict)
    planned = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/batches",
            json={
                "title": "Mark the fictional entries",
                "workflow": workflow,
                "content_version": bindings["content_version"],
                "corpus_version": bindings["corpus_version"],
                "scope": {"corpus": "bound"},
                "settings": {
                    "concurrency": 1,
                    "human_steps": "skip",
                    "change_sets": {"mode": "per_item"},
                },
                "thread_settings": facts["settings"],
                "connector_id": world.connector_id,
                "client_request_id": "batch-problem-batch",
            },
            headers=world.headers,
        ),
        201,
    )
    batch_id = str(planned["batch_id"])
    _ok(world.client.post(f"/api/batches/{batch_id}/start", headers=world.headers))
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    accept_turn(connector, start)
    connector.send_text(message("turn.finished", _usage_limit(str(start["turn_id"]))))
    receive_until(connector, "turn.finished.ack")

    def failed(items: list[JsonValue]) -> bool | None:
        return True if items and at(items[0], "state") == "failed" else None

    items_until(world, batch_id, failed, "The batch item's failing")
    return batch_id


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    client.cookies.clear()
    change_set = _ChangeSet(client, world)
    (annotate,) = change_set.refs("step")
    workflow = change_set.create("workflow", _workflow("Annotate", [("annotate", annotate, {})]))
    with connected_connector(world) as connector:
        batch = _failed_batch(world, connector, workflow)
    pages = {"batch": f"/batches/{batch}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
