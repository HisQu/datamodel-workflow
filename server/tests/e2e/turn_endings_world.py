"""Runs whose agent turn failed or stopped short, for the sandbox's walk of what such a Run says and
offers next (Johannes, 25 Nov 14:16, F133), staged for `just sandbox walk`.

    python -m tests.e2e.turn_endings_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM:
- "signin": the agent's sign-in on the host's PC expired during the turn;
- "mode": the agent no longer offers the permission mode chosen for it on that PC;
- "limit": the agent stopped at its limit of LLM requests before it gave the step's required result;
- "timeout": the turn ran past its time limit.
The stage's administrator, Ada Fictional, hosts every Run. Fictional people and texts only.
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
from tests.support import at, facts_of, workflow_of
from tests.threads.fictional_threads import annotation_step, finished_payload

if TYPE_CHECKING:
    from collections.abc import Callable

    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

type Ending = Callable[[dict[str, JsonValue]], dict[str, JsonValue]]


def _problem(
    start: dict[str, JsonValue], code: str, status: int, detail: str, **details: JsonValue
) -> JsonValue:
    turn_id = str(start["turn_id"])
    return {
        "type": f"urn:dmw:error:{code}",
        "title": code,
        "status": status,
        "detail": detail,
        "instance": f"urn:dmw:connector-message:{turn_id}",
        "code": code,
        "request_id": turn_id,
        "details": details,
    }


def _signed_out(start: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """The agent's sign-in expired while it answered, as the connector reports it (F-2)."""
    problem = _problem(
        start,
        "agent_unavailable",
        503,
        "The agent is not logged in on the host's PC.",
        reason="not_logged_in",
        agent_error_code=-32000,
        agent_id=str(at(start, "route", "agent_id")),
    )
    return {**finished_payload(str(start["turn_id"]), outcome="failed"), "problem": problem}


def _mode_retired(start: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """The agent dropped the permission mode its owner chose on the PC (CN-8)."""
    problem = _problem(
        start,
        "agent_unavailable",
        503,
        "The agent does not offer the permission mode chosen for it on this PC.",
        reason="permission_mode_unavailable",
        agent_id=str(at(start, "route", "agent_id")),
    )
    return {
        **finished_payload(str(start["turn_id"]), outcome="failed", provider_contact="none"),
        "problem": problem,
    }


def _limited(start: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """The agent stopped at its limit of LLM requests, before it submitted the step's result."""
    return {
        **finished_payload(str(start["turn_id"]), answer="I read the entry and began to mark it."),
        "stop_reason": "max_turn_requests",
    }


def _timed_out(start: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """The turn ran past its limit (CN-11)."""
    limits = start["limits"]
    assert isinstance(limits, dict)
    problem = _problem(
        start,
        "turn_timed_out",
        504,
        "The turn ran past its time limit.",
        timeout_seconds=limits["timeout_seconds"],
    )
    return {**finished_payload(str(start["turn_id"]), outcome="failed"), "problem": problem}


def _ended(
    world: ApiWorld, connector: WebSocketTestSession, thread_id: str, ending: Ending
) -> None:
    """Attach the Run; its agent turn ends as `ending` says; the host saves it again."""
    _ok(
        world.client.post(
            f"/api/threads/{thread_id}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
    )
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    accept_turn(connector, start)
    connector.send_text(message("turn.finished", ending(start)))
    receive_until(connector, "turn.finished.ack")
    _ok(world.client.post(f"/api/threads/{thread_id}/detach", headers=world.headers))


def _required_workflow(change_set: _ChangeSet) -> str:
    """The world's annotation step, its marks required: a turn without them fails the step."""
    (prompt,) = change_set.refs("prompt")
    (labels,) = change_set.refs("label_list")
    step = annotation_step(prompt, labels.split("@")[0], required=True)
    required = change_set.create("step", step.model_dump(mode="json"))
    return change_set.create(
        "workflow", _workflow("Annotate, marks required", [("annotate", required, {})])
    )


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    client.cookies.clear()
    change_set = _ChangeSet(client, world)
    required = _required_workflow(change_set)
    version = change_set.version()
    annotate = str(workflow_of(world.thread_body))
    bound = str(at(facts_of(world.thread_body), "bindings", "content_version"))
    runs: dict[str, tuple[str, str, str, Ending]] = {
        "signin": ("A turn whose sign-in expired", annotate, bound, _signed_out),
        "mode": ("A turn without its permission mode", annotate, bound, _mode_retired),
        "limit": ("A turn stopped at its limit", required, version, _limited),
        "timeout": ("A turn past its time limit", annotate, bound, _timed_out),
    }
    pages: dict[str, str] = {}
    with connected_connector(world) as connector:
        for key, (title, workflow, content, ending) in runs.items():
            thread_id = _started(
                client, world, key=key, title=title, workflow=workflow, version=content
            )
            _ended(world, connector, thread_id, ending)
            pages[key] = f"/threads/{thread_id}"
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
