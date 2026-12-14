"""Runs on each permission mode, for the sandbox's walk of one permission choice per Run
(connector.md TA-3; Johannes, 2 Dec 17:22: "run picks that ceiling but auto is standard").

    python -m tests.e2e.permission_mode_world --sandbox-stage

Stages, through every real module and the fake connector, with no LLM, the world's annotation
Workflow on its one entry, hosted by Ada Fictional on her PC, whose fake agent offers Ask first,
Auto and Full access under names of its own, as a 0.1.16 connector reports them:

- `auto`: started with no choice, so on Auto, the default. Its agent turn reads the entry
  (`read_source_text`) and submits its marks (`submit_annotations`), the project's DMW tools
  the step offers, with no tool chosen for it by anyone.
- `ask_first`, `full_access`: the same Run on Ask first and on Full access.
- `withheld`: Full access chosen for the PC once its agent offers only Ask first and Auto: the
  server does not put it live there, and the Run stays saved.

The stage log prints, per Run, the mode its `turn.start` carried, and the refusal. A scripted
agent, not a real one: what a real agent's session does in each mode is the connector's
(acpPermissionModes.test.ts). Fictional people and texts only.
"""

from __future__ import annotations

import copy
import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.run_actions_world import ANNOTATIONS, _started
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, facts_of, workflow_of
from tests.threads.fictional_threads import capability_report, finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

FEATURES: Final = ("run_boxes/1", "run_permission_modes/1")
# The fake agent's own names for its modes, so a screen shows they are the agent's words.
OFFERED: Final[dict[str, tuple[str, str]]] = {
    "standard": ("Fake: ask every time", "The fake agent asks before each action."),
    "auto_review": ("Fake: auto", "The fake agent asks only for what it judges unsafe."),
    "full_access": ("Fake: no questions", "The fake agent never asks. Use with care."),
}


def _report(*kinds: str) -> dict[str, JsonValue]:
    """The fake connector's report, its agent offering `kinds`."""
    report = copy.deepcopy(capability_report())
    agents = report["agents"]
    assert isinstance(agents, list)
    assert isinstance(agents[0], dict)
    offered: list[JsonValue] = [
        {"kind": kind, "display_name": OFFERED[kind][0], "description": OFFERED[kind][1]}
        for kind in kinds
    ]
    agents[0]["permission_modes"] = offered
    return report


def _run(world: ApiWorld, connector: WebSocketTestSession, key: str, mode: str | None) -> str:
    """A Run of the world's Workflow on `mode` (`None`: no choice), live on the PC: its agent
    reads the entry, submits its marks with the step's tools and finishes; then it is saved."""
    settings = facts_of(world.thread_body)["settings"]
    assert isinstance(settings, dict)
    chosen = settings if mode is None else {**settings, "permission_mode": mode}
    version = at(facts_of(world.thread_body), "bindings", "content_version")
    thread_id = _started(
        world.client,
        world,
        key=key,
        title=f"Mark the entry ({key.replace('_', ' ')})",
        workflow=str(workflow_of(world.thread_body)),
        version=str(version),
        settings=chosen,
    )
    _ok(
        world.client.post(
            f"/api/threads/{thread_id}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
    )
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    print(compact_json_text({key: {"turn.start permission_mode": start.get("permission_mode")}}))  # noqa: T201
    accept_turn(connector, start)
    token = str(at(start, "mcp", "token"))
    read = _tool(world, token, "read_source_text", {"reference": "1/1"})
    assert read["isError"] is False, read
    marks: list[JsonValue] = [
        {"segment_path": p, "quote": q, "label": label} for p, q, label in ANNOTATIONS
    ]
    submitted = _tool(world, token, "submit_annotations", {"annotations": marks})
    assert submitted["isError"] is False, submitted
    finished = finished_payload(str(start["turn_id"]), answer="Read the entry and marked it.")
    connector.send_text(message("turn.finished", finished))
    receive_until(connector, "turn.finished.ack")
    _ok(world.client.post(f"/api/threads/{thread_id}/detach", headers=world.headers))
    return thread_id


def _withheld(world: ApiWorld) -> str:
    """A Run on Full access, which the PC's agent no longer offers: refused, it stays saved."""
    settings = facts_of(world.thread_body)["settings"]
    assert isinstance(settings, dict)
    version = at(facts_of(world.thread_body), "bindings", "content_version")
    thread_id = _started(
        world.client,
        world,
        key="withheld",
        title="Mark the entry (full access, not offered)",
        workflow=str(workflow_of(world.thread_body)),
        version=str(version),
        settings={**settings, "permission_mode": "full_access"},
    )
    with connected_connector(world, features=FEATURES, report=_report("standard", "auto_review")):
        refused = world.client.post(
            f"/api/threads/{thread_id}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
    assert refused.status_code == 503, refused.text
    details = at(refused.json(), "details")
    print(compact_json_text({"withheld": {"refused": refused.status_code, "details": details}}))  # noqa: T201
    return thread_id


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    client.cookies.clear()
    pages: dict[str, str] = {}
    with connected_connector(world, features=FEATURES, report=_report(*OFFERED)) as connector:
        for key, mode in (
            ("auto", None),
            ("ask_first", "standard"),
            ("full_access", "full_access"),
        ):
            pages[key] = f"/threads/{_run(world, connector, key, mode)}"
    pages["withheld"] = f"/threads/{_withheld(world)}"
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
