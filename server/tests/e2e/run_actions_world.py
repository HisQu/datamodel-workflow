"""Runs whose header and actions depend on who reads them, for the sandbox's walks (W-22 landing 3
slice 4: module C says what each refused action is about), staged for `just sandbox walk`.

    python -m tests.e2e.run_actions_world --sandbox-stage

Stages, into the database `DMW_LOCAL_CONFIGURATION_FILE` names, through every real module and
a fake connector, with no LLM:
- "annotated": the annotation Workflow's agent turn submitted a Person and a Place and finished,
  then its host saved it: the Run view's annotation entry, in the shared span view;
- "ready": the annotation step on request, not run yet: a non-host may not run, skip or run to it;
- "closed": the same, closed by its host: Reopen and Fork, and no step controls;
- "left": the same, after it left its Workflow: its host resumes it;
- "busy": the annotation Workflow's agent turn waiting for a free slot on the host's PC, with the
  host role offered to Konrad: accepting waits for the turn.
The stage's administrator, Ada Fictional, hosts every Run; Konrad Quellenfeld contributes; Rita
Lesefeld reads (she may comment, not propose changes). Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.threads_setup import (
    _new,
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.sandbox_cast import KONRAD, RITA
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at, facts_of, workflow_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

# What the annotated Run's agent marks in `threads_setup.ENTRY`: (segment, words, label).
ANNOTATIONS: tuple[tuple[str, str, str], ...] = (
    ("head", "Ortwin Fabelmann", "person"),
    ("subentry.1", "Sonstwo", "place"),
)


def _on_request(client: TestClient, world: ApiWorld) -> tuple[str, str]:
    """A Workflow of the world's annotation step that starts only on request, and the content
    version holding it."""
    listed = client.get(
        f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers
    )
    assert listed.status_code == 200, listed.text
    change_sets: list[JsonValue] = listed.json()
    (made,) = (
        item for item in change_sets if at(item, "title") == "Add the fictional annotation Workflow"
    )
    detail = _ok(
        client.get(f"/api/content/change-sets/{at(made, 'change_set_id')}", headers=world.headers)
    )
    step = _new(detail, "step")
    workflow: JsonValue = {
        "kind": "workflow",
        "name": "Annotate on request",
        "description": "Marks the people and places of one fictional entry when asked.",
        "structure": {"kind": "sequence"},
        "exports": {},
        "derived_from": None,
        "steps": [
            {
                "key": "annotate",
                "step": step,
                "role": "main",
                "start": "on_request",
                "input_bindings": {},
            }
        ],
    }
    view = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={
                "title": "Add the fictional on-request Workflow",
                "edits": [{"operation": "create", "content": workflow}],
            },
            headers=world.headers,
        ),
        201,
    )
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    return _new(view, "workflow"), f"{content['collection_id']}@{view['head']}"


def _started(
    client: TestClient,
    world: ApiWorld,
    *,
    key: str,
    title: str,
    workflow: str,
    version: str,
    settings: dict[str, JsonValue] | None = None,
) -> str:
    """A saved Run, hosted by the administrator, on the world's entry and LLM, with the world's
    settings or `settings`."""
    facts = facts_of(world.thread_body)
    bindings = facts["bindings"]
    assert isinstance(bindings, dict)
    started = _ok(
        client.post(
            f"/api/projects/{world.project_id}/threads",
            json={
                "title": title,
                "workflow": workflow,
                "bindings": {**bindings, "content_version": version},
                "settings": facts["settings"] if settings is None else settings,
                "client_request_id": f"start-{key}",
            },
            headers=world.headers,
        ),
        201,
    )
    return str(started["thread_id"])


def _last_entry(client: TestClient, world: ApiWorld, thread_id: str) -> int:
    overview = _ok(client.get(f"/api/threads/{thread_id}", headers=world.headers))
    last = at(overview, "facts", "projection", "through_entry")
    assert isinstance(last, int)
    return last


def _annotated(world: ApiWorld, connector: WebSocketTestSession) -> str:
    """The world's own Run: its agent submits the annotations and finishes; its host saves it."""
    start = _started_turn(world, connector)
    accept_turn(connector, start)
    submitted = _tool(
        world,
        str(at(start, "mcp", "token")),
        "submit_annotations",
        {
            "annotations": [
                {"segment_path": path, "quote": words, "label": label}
                for path, words, label in ANNOTATIONS
            ]
        },
    )
    assert submitted["isError"] is False, submitted
    connector.send_text(
        message(
            "turn.finished",
            finished_payload(str(start["turn_id"]), answer="Marked one person and one place."),
        )
    )
    receive_until(connector, "turn.finished.ack")
    thread_id = world.thread_id
    _ok(world.client.post(f"/api/threads/{thread_id}/detach", headers=world.headers))
    return thread_id


def _busy(client: TestClient, world: ApiWorld, connector: WebSocketTestSession) -> str:
    """A Run of the annotation Workflow whose agent turn the host's PC has no free slot for: the
    connector turns it down for now, so the turn stays open."""
    bindings = at(facts_of(world.thread_body), "bindings")
    thread_id = _started(
        client,
        world,
        key="busy",
        title="Annotate the entry again",
        workflow=str(workflow_of(world.thread_body)),
        version=str(at(bindings, "content_version")),
    )
    _ok(
        client.post(
            f"/api/threads/{thread_id}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
    )
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    turn_id = str(start["turn_id"])
    busy = "connector_busy"
    connector.send_text(
        message(
            "turn.rejected",
            {
                "turn_id": turn_id,
                "attempt": start["attempt"],
                "retriable": True,
                "problem": {
                    "type": f"urn:dmw:error:{busy}",
                    "title": busy,
                    "status": 503,
                    "detail": "No free agent process slot.",
                    "instance": f"urn:dmw:connector-message:{turn_id}",
                    "code": busy,
                    "request_id": turn_id,
                    "details": {},
                },
            },
        )
    )
    connector.send_text(message("heartbeat", {"running_turn_ids": [], "free_turn_slots": 0}))
    receive_until(connector, "heartbeat.ack")
    return thread_id


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    admin = signed_in(DmwApiClient(TestClientTransport(client)), ada)
    konrad = approved_member(admin, KONRAD, Membership(world.project_id, ProjectRole.CONTRIBUTOR))
    rita = approved_member(admin, RITA, Membership(world.project_id, ProjectRole.READER))
    # Accepting an invitation may leave its session in the test client's jar; the stage goes on
    # as the administrator, by her bearer token alone.
    client.cookies.clear()
    workflow, version = _on_request(client, world)
    ready = _started(
        client, world, key="ready", title="Annotate on request", workflow=workflow, version=version
    )
    closed = _started(
        client, world, key="closed", title="Annotate, closed", workflow=workflow, version=version
    )
    _ok(client.post(f"/api/threads/{closed}/close", headers=world.headers))
    left = _started(
        client, world, key="left", title="Annotate, left", workflow=workflow, version=version
    )
    _ok(
        client.post(
            f"/api/threads/{left}/workflow-actions",
            json={"event": "left", "expected_last_entry_number": _last_entry(client, world, left)},
            headers=world.headers,
        ),
        201,
    )
    with connected_connector(world) as connector:
        annotated = _annotated(world, connector)
        busy = _busy(client, world, connector)
    _ok(
        client.post(
            f"/api/threads/{busy}/host-offers",
            json={"to_user": konrad.user_id},
            headers=world.headers,
        ),
        201,
    )
    pages = {
        name: f"/threads/{thread_id}"
        for name, thread_id in (
            ("annotated", annotated),
            ("ready", ready),
            ("closed", closed),
            ("left", left),
            ("busy", busy),
        )
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada, "contributor": konrad, "reader": rita}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
