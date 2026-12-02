"""The world of the annotation half of the bulk review walk (#100, #180) for `just sandbox
walk`: a batch over six fictional entries whose Runs extract instance data and wait at their
acceptance steps. On three entries the agent marks a statement as one the passage leaves
ambiguous (`claim: unresolved`): uncertain results, which module D leaves out of a decision
together, each to be decided on its own Run.

    python -m tests.e2e.bulk_review_results_world --sandbox-stage

Through every real module and a fake connector, with no LLM. Ada Fictional administers the
project and hosts every Run. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from collections import Counter
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.draft_support import draft_text, draft_tool
from tests.api.routes.data.test_instance_data_routes import MODEL, PREFIX_LINES
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.bulk_decision_world import _all_waiting
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.e2e.skip_states_world import _ChangeSet, _workflow
from tests.support import at, facts_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

ENTRIES: Final = tuple(
    (f"3/{number}", f"Ortwin Fabelmann, {role}.\n1. Witnesses a charter in Sonstwo; sealed.")
    for number, role in enumerate(("notary", "canon", "abbot", "scribe", "prior", "cantor"), 1)
)
"""Each entry names Ortwin in its head, the quote every statement gives as evidence."""

ACCEPT_STEP: Final[JsonValue] = {
    "kind": "step",
    "definition": {
        "kind": "human",
        "name": "Accept the instance data",
        "description": "A curator accepts the fictional instance data, or rejects it.",
        "instructions": "Accept the instance data, or reject it with a reason.",
        "inputs": {"result": {"accepts": ["instance_data"], "required": True}},
        "response": {"kind": "decide_results", "input": "result"},
    },
}


def _imported(world: ApiWorld) -> str:
    """The corpus version with every entry added, one segment each."""
    bindings = at(facts_of(world.thread_body), "bindings")
    corpus_id, _, head = str(at(bindings, "corpus_version")).partition("@")
    imported = _ok(
        world.client.post(
            f"/api/corpora/{corpus_id}/imports",
            json={
                "mode": "upsert",
                "expected_version": head,
                "segmentation": None,
                "documents": [{"key": key, "text": text, "metadata": {}} for key, text in ENTRIES],
            },
            headers=world.headers,
        )
    )
    return str(imported["version"])


def _extracts(world: ApiWorld, connector: WebSocketTestSession, *, uncertain: bool) -> None:
    """The next agent turn states that its entry names Ortwin, as a statement the passage
    leaves ambiguous when `uncertain`, and finishes."""
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    accept_turn(connector, start)
    statement: dict[str, JsonValue] = {
        "turtle": 'entity:ortwin a ex:Person ; ex:name "Ortwin Fabelmann" .',
        "evidence": [{"segment_path": "head", "quote": "Ortwin Fabelmann"}],
    }
    if uncertain:
        statement["claim"] = "unresolved"
    submitted = draft_tool(
        world,
        connector,
        str(at(start, "mcp", "token")),
        "submit_instance_data",
        draft_text([statement], PREFIX_LINES),
    )
    assert submitted["isError"] is False, submitted
    connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
    receive_until(connector, "turn.finished.ack")


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    client.cookies.clear()
    change_set = _ChangeSet(client, world)
    (extract,) = change_set.refs("step")
    accept = change_set.create("step", ACCEPT_STEP)
    workflow = change_set.create(
        "workflow",
        _workflow(
            "Extract and accept",
            [
                ("extract", extract, {}),
                ("accept", accept, {"result": {"from_step": "extract", "part": "result"}}),
            ],
        ),
    )
    content_version = change_set.version()
    corpus_version = _imported(world)
    keys = [key for key, _ in ENTRIES]
    with connected_connector(world) as connector:
        # A batch is planned on a connector that has reported to the server.
        facts = facts_of(world.thread_body)
        planned = _ok(
            client.post(
                f"/api/projects/{world.project_id}/batches",
                json={
                    "title": "Extract the fictional entries",
                    "workflow": workflow,
                    "content_version": content_version,
                    "corpus_version": corpus_version,
                    "scope": {"documents": keys},
                    "settings": {
                        "concurrency": 1,
                        "human_steps": "skip",
                        "change_sets": {"mode": "per_item"},
                    },
                    "thread_settings": facts["settings"],
                    "connector_id": world.connector_id,
                    "client_request_id": "bulk-review-results",
                },
                headers=world.headers,
            ),
            201,
        )
        batch_id = str(planned["batch_id"])
        _ok(client.post(f"/api/batches/{batch_id}/start", headers=world.headers))
        for number in range(len(keys)):
            _extracts(world, connector, uncertain=number % 2 == 1)
        _all_waiting(world, batch_id, len(keys))
    read = _ok(client.get(f"/api/batches/{batch_id}/acceptances", headers=world.headers))
    results = read["results"]
    assert isinstance(results, list)
    refusals = Counter(at(result, "bulk_refusal") for result in results)
    assert refusals == {"uncertain_statement": 3, None: 3}, read
    pages = {"batch": f"/batches/{batch_id}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the batch
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
