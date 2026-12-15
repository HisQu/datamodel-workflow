"""A fictional Run whose agent's tool run outlives the agent's turn, for `just sandbox walk`
(Sol high r1 on the Run badge, 4 Nov: an agent's `run_tool` may outlive its turn, and the Run
then works, not done).

    python -m tests.e2e.tool_run_world --sandbox-stage

Stages, into the database `DMW_LOCAL_CONFIGURATION_FILE` names, through every real module, the
server's MCP endpoint and a fake connector speaking every feature the server does, with no LLM:
- `tool-run`: a one-step Workflow whose agent step may run a fictional tool. Its agent asks the
  MCP endpoint's `run_tool`; the connector accepts the run and never finishes it, so the call
  answers that the tool still runs (`run_tool_wait_seconds`), and the agent ends its turn.
  The run stays open: the Run works.
The administrator, Ada Fictional, hosts it; Konrad Quellenfeld contributes, so he sees it under
Shared. The sandbox's server saves the Run once its PC stayed away past the offline grace, so a
walk sees it working only in its first minute. Fictional people and texts only.
"""

from __future__ import annotations

import sys
import time
from concurrent.futures import Future, ThreadPoolExecutor
from typing import TYPE_CHECKING, Final

from dmw.accounts import ProjectRole
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from dmw.threads.protocol.tool_runs import TOOL_RUNS_V2_FEATURE
from dmw.threads.protocol.tool_turns import TOOL_RUNS_IN_TURN_FEATURE
from tests.api.library_extraction import connected_connector
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import _new, _ok, accept_turn, build_api_world, message
from tests.e2e.run_graph_world import _started, _step, _workflow
from tests.e2e.sandbox_cast import KONRAD
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, facts_of
from tests.threads.fictional_threads import finished_payload
from tests.threads.process_support import expand_tool
from tests.threads.services.mcp_calls.run_tool_support import _agent_step

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

ANSWER_WAIT_SECONDS: Final = 180
"""How long staging waits for `run_tool` to answer; the server answers after its own wait."""
HEARTBEAT_SECONDS: Final = 10.0
"""How often the fake connector says it is there while the call waits: the hub takes a PC
silent for three heartbeat intervals (3 x 15 s) as gone, which is less than `run_tool`'s wait."""
CALL_SETTLES_SECONDS: Final = 2.0
"""How long the call gets to be refused before staging waits for its run."""
FEATURES: Final = (TOOL_RUNS_V2_FEATURE, TOOL_RUNS_IN_TURN_FEATURE)
"""What the fake connector speaks: tool runs, also inside an agent turn, as the `run_tool`
tests' connectors do (`tests/threads/services/mcp_calls/test_run_tool.py`)."""


def _receive_until(
    connector: WebSocketTestSession, message_type: str, seen: list[str]
) -> dict[str, JsonValue]:
    """The next `message_type` from the server; each message it skips is named in `seen`, which
    the stage's log prints if the server ends the socket first, with its close code, and each
    `error` frame as it comes."""
    while True:
        try:
            received: dict[str, JsonValue] = connector.receive_json()
        except Exception as ended:
            code, reason = getattr(ended, "code", None), getattr(ended, "reason", "")
            ended_by = f"code {code}, {reason!r}"
            print(f"The connector's socket ended ({ended_by}); it had received {seen}.")  # noqa: T201
            raise
        if received["type"] == "error":
            print(f"The server sent an error frame: {received}")  # noqa: T201
        seen.append(str(received["type"]))
        if received["type"] == message_type:
            return received


def _beating_until_answered(
    connector: WebSocketTestSession,
    call: Future[dict[str, JsonValue]],
    running: list[JsonValue],
    seen: list[str],
) -> dict[str, JsonValue]:
    """`call`'s answer, the fake connector heartbeating meanwhile with `running` on, as a PC's
    connector does every heartbeat interval."""
    waited = 0.0
    while not call.done():
        if waited > ANSWER_WAIT_SECONDS:
            unanswered = f"run_tool did not answer within {ANSWER_WAIT_SECONDS} s"
            raise AssertionError(unanswered)
        connector.send_text(
            message("heartbeat", {"running_turn_ids": running, "free_turn_slots": 0})
        )
        _receive_until(connector, "heartbeat.ack", seen)
        time.sleep(HEARTBEAT_SECONDS)
        waited += HEARTBEAT_SECONDS
    return call.result()


def _view(value: JsonValue) -> dict[str, JsonValue]:
    assert isinstance(value, dict), value
    return value


def _publish(client: TestClient, world: ApiWorld, author: DmwApiClient) -> tuple[str, str, str]:
    """The fictional tool, a Workflow whose one agent step may run it, and the content version
    holding them. A tool runs only once its version was merged (`tool_not_reviewed`), and an
    executable item needs a curator who did not write it: Konrad proposes the change set, the
    administrator approves and merges it."""
    edits: list[JsonValue] = [
        {"operation": "create", "content": expand_tool().model_dump(mode="json")},
        {
            "operation": "create",
            "content": {
                "kind": "prompt",
                "name": "Expand with the tool",
                "text": "Expand the entry's abbreviations with the tool.",
            },
        },
    ]
    view = _view(
        author.json(
            "POST",
            f"/projects/{world.project_id}/content/change-sets",
            json_body={"title": "Add the fictional tool run", "edits": edits},
        )
    )
    change_set = str(at(view, "change_set", "change_set_id"))
    tool, prompt = _new(view, "tool"), _new(view, "prompt")
    commits = f"/content/change-sets/{change_set}/commits"
    step: JsonValue = {
        "operation": "create",
        "content": _agent_step(prompt, tool).model_dump(mode="json"),
    }
    view = _view(
        author.json("POST", commits, json_body={"expected_head": view["head"], "edits": [step]})
    )
    flow = _workflow("Expand with a tool", [_step("expand", _new(view, "step"), "automatic")])
    view = _view(
        author.json("POST", commits, json_body={"expected_head": view["head"], "edits": [flow]})
    )
    # Konrad's session leaves the test client's jar; the administrator goes on by her token alone.
    client.cookies.clear()
    reviewed = f"/api/content/change-sets/{change_set}"
    _ok(
        client.post(
            f"{reviewed}/decisions",
            json={"kind": "approve", "reviewed_head": view["head"]},
            headers=world.headers,
        )
    )
    _ok(
        client.post(
            f"{reviewed}/merge",
            json={"reviewed_head": view["head"], "reason": "The fictional tool run's items."},
            headers=world.headers,
        )
    )
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    return _new(view, "workflow"), f"{content['collection_id']}@{view['head']}", tool


def _units(world: ApiWorld) -> JsonValue:
    """The fictional text units the agent hands the tool."""
    subject = str(at(facts_of(world.thread_body), "bindings", "subject"))
    return [
        {
            "unit": subject,
            "text": "Br. Ortwin",
            "text_sha256": "sha256:" + "1" * 64,
            "source_map": [],
        }
    ]


def _tool_run_outlives_its_turn(client: TestClient, world: ApiWorld, author: DmwApiClient) -> str:
    workflow, version, tool = _publish(client, world, author)
    seen: list[str] = []
    with connected_connector(world, FEATURES) as connector:
        run = _started(
            client,
            world,
            key="tool-run",
            title="Expand with a tool",
            workflow=workflow,
            version=version,
        )
        agent = _receive_until(connector, "turn.start", seen)["payload"]
        assert isinstance(agent, dict)
        accept_turn(connector, agent)
        token = str(at(agent, "mcp", "token"))
        arguments: dict[str, JsonValue] = {
            "tool": tool,
            "parameters": {},
            "inputs": {"units": _units(world)},
        }
        # The agent's call waits for the run's result, so it goes on beside the connector's socket.
        with ThreadPoolExecutor(max_workers=1) as pool:
            call = pool.submit(_tool, world, token, "run_tool", arguments)
            time.sleep(CALL_SETTLES_SECONDS)
            if call.done():  # it answered at once: say why, rather than wait for a run never sent
                refused = f"run_tool answered before its run started: {call.result()}"
                raise AssertionError(refused)
            started = _receive_until(connector, "turn.start", seen)["payload"]
            assert isinstance(started, dict)
            accept_turn(connector, started)
            running: list[JsonValue] = [str(agent["turn_id"]), str(started["turn_id"])]
            answer = _beating_until_answered(connector, call, running, seen)
        assert at(answer, "structuredContent", "problem", "code") == "tool_timed_out", answer
        connector.send_text(
            message(
                "turn.finished", finished_payload(str(agent["turn_id"]), answer="The tool runs on.")
            )
        )
        _receive_until(connector, "turn.finished.ack", seen)
        _check_working(client, world, run)
    return run


def _check_working(client: TestClient, world: ApiWorld, run: str) -> None:
    """The Run works while its agent's tool run is open, on its page and its list line alike."""
    facts = at(_ok(client.get(f"/api/threads/{run}", headers=world.headers)), "facts")
    assert at(facts, "projection", "display_status") == "working", facts
    listed = client.get(f"/api/projects/{world.project_id}/threads", headers=world.headers)
    assert listed.status_code == 200, listed.text
    (line,) = (item for item in listed.json() if at(item, "thread_id") == run)
    assert at(line, "projection", "display_status") == "working", line


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    admin = signed_in(DmwApiClient(TestClientTransport(client)), ada)
    konrad = approved_member(admin, KONRAD, Membership(world.project_id, ProjectRole.CONTRIBUTOR))
    # Accepting an invitation may leave its session in the test client's jar; the stage goes on
    # as the administrator, by her bearer token alone.
    client.cookies.clear()
    author = signed_in(DmwApiClient(TestClientTransport(client)), konrad)
    run = _tool_run_outlives_its_turn(client, world, author)
    pages = {"tool-run": f"/threads/{run}"}
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Run
    return Seed({"administrator": ada, "contributor": konrad}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
