"""Three fictional Runs for the run graph's screenshots (WD-4, L-4), staged for `just sandbox walk`.

    python -m tests.e2e.run_graph_world --sandbox-stage

Stages, into the database `DMW_LOCAL_CONFIGURATION_FILE` names, through every real module and
a fake connector, with no LLM:
- `run1`: "Check a register entry", its first person step answered, the second waiting;
- `run2`: the one-step annotation Workflow, its agent turn finished with an answer;
- `run3`: "Check and sign off", whose sub-workflow stopped part way: its person step answered,
  its agent step starting only on request;
- `run4`: the annotation Workflow again, its agent turn waiting for a free slot on the host's PC.
The administrator, Ada Fictional, hosts every Run; Konrad Quellenfeld contributes, so he sees
them under Shared, run1 waiting for Ada. Staging checks each Run's projection, prints the Runs'
pages and leaves both people and those pages to the walk (`tests/e2e/sandbox_seed.py`).
Fictional people and texts only.
"""

from __future__ import annotations

import sys
import time
from typing import TYPE_CHECKING, Final

from dmw.accounts import ProjectRole
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.routes.threads.test_threads_routes import _started_turn
from tests.api.threads_setup import (
    _new,
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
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
from tests.support import at, facts_of, workflow_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

REQUEST_WAIT_SECONDS: Final = 20.0
"""How long staging waits for the runner to ask a person step, before it fails."""


def _person_step(name: str, instructions: str) -> dict[str, JsonValue]:
    return {
        "operation": "create",
        "content": {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": name,
                "description": "A participant checks the fictional entry.",
                "instructions": instructions,
                "inputs": {},
                "response": {"kind": "text"},
            },
        },
    }


def _workflow(name: str, steps: list[JsonValue]) -> dict[str, JsonValue]:
    return {
        "operation": "create",
        "content": {
            "kind": "workflow",
            "name": name,
            "description": "A fictional check of a register entry.",
            "structure": {"kind": "sequence"},
            "exports": {},
            "steps": steps,
            "derived_from": None,
        },
    }


def _step(key: str, step: str, start: str) -> JsonValue:
    return {"key": key, "step": step, "role": "main", "start": start, "input_bindings": {}}


def _commit(
    client: TestClient,
    world: ApiWorld,
    change_set: str,
    view: dict[str, JsonValue],
    edit: dict[str, JsonValue],
) -> dict[str, JsonValue]:
    return _ok(
        client.post(
            f"/api/content/change-sets/{change_set}/commits",
            json={"expected_head": view["head"], "edits": [edit]},
            headers=world.headers,
        )
    )


def _annotation_step(client: TestClient, world: ApiWorld) -> str:
    """The world's agent step, as its Workflow's change set made it."""
    change_sets = client.get(
        f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers
    )
    assert change_sets.status_code == 200, change_sets.text
    listed: list[JsonValue] = change_sets.json()
    made = next(
        item for item in listed if at(item, "title") == "Add the fictional annotation Workflow"
    )
    detail = _ok(
        client.get(f"/api/content/change-sets/{at(made, 'change_set_id')}", headers=world.headers)
    )
    return next(str(at(item, "new")) for item in _items(detail, "step"))


def _publish(client: TestClient, world: ApiWorld) -> tuple[str, str, str]:
    """The two Workflows the person-step Runs follow, and the content version holding them. A
    due person step is asked whatever its start (`runner.py`), so the sub-workflow that stops
    part way ends on the world's agent step, which starts only on request."""
    annotate = _annotation_step(client, world)
    view = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={
                "title": "Add the fictional checks",
                "edits": [
                    _person_step("Read the entry", "Read the entry and note what it asks for."),
                    _person_step("Confirm the entry", "Confirm the entry is complete."),
                ],
            },
            headers=world.headers,
        ),
        201,
    )
    change_set = str(at(view, "change_set", "change_set_id"))
    steps = {str(at(item, "name")): str(at(item, "new")) for item in _items(view, "step")}
    read, confirm = steps["Read the entry"], steps["Confirm the entry"]
    view = _commit(
        client,
        world,
        change_set,
        view,
        _workflow(
            "Check a register entry",
            [_step("read", read, "automatic"), _step("confirm", confirm, "automatic")],
        ),
    )
    check = _new(view, "workflow")
    view = _commit(
        client,
        world,
        change_set,
        view,
        _workflow(
            "Read, then annotate on request",
            [_step("read", read, "automatic"), _step("annotate", annotate, "on_request")],
        ),
    )
    part = next(
        str(at(item, "new"))
        for item in _items(view, "workflow")
        if at(item, "name") == "Read, then annotate on request"
    )
    view = _commit(
        client,
        world,
        change_set,
        view,
        _workflow(
            "Check and sign off",
            [
                {"key": "check", "workflow": part, "role": "main"},
                _step("sign_off", confirm, "automatic"),
            ],
        ),
    )
    sign_off = next(
        str(at(item, "new"))
        for item in _items(view, "workflow")
        if at(item, "name") == "Check and sign off"
    )
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    return check, sign_off, f"{content['collection_id']}@{view['head']}"


def _items(view: dict[str, JsonValue], kind: str) -> list[JsonValue]:
    items = view["items"]
    assert isinstance(items, list)
    return [item for item in items if at(item, "kind") == kind]


def _started(
    client: TestClient, world: ApiWorld, *, key: str, title: str, workflow: str, version: str
) -> str:
    """Start and attach a Run; `key` names its start request (letters, digits, `_.:-`)."""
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
                "settings": facts["settings"],
                "client_request_id": f"start-{key}",
            },
            headers=world.headers,
        ),
        201,
    )
    thread_id = str(started["thread_id"])
    _ok(
        client.post(
            f"/api/threads/{thread_id}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
    )
    return thread_id


def _answer_waiting(client: TestClient, world: ApiWorld, thread_id: str, comment: str) -> None:
    """Answer the person step the runner asked, once it has."""
    deadline = time.monotonic() + REQUEST_WAIT_SECONDS
    while True:
        projection = at(
            _ok(client.get(f"/api/threads/{thread_id}", headers=world.headers)),
            "facts",
            "projection",
        )
        waiting = projection.get("open_human_step") if isinstance(projection, dict) else None
        if isinstance(waiting, dict):
            break
        if time.monotonic() > deadline:
            unasked = f"No person step was asked in {thread_id}."
            raise RuntimeError(unasked)
        time.sleep(0.2)
    request = waiting["request_entry"]
    _ok(
        client.post(
            f"/api/threads/{thread_id}/human-inputs",
            json={
                "answers_entry": request,
                "comment": comment,
                "client_request_id": f"answer-{request}",
            },
            headers=world.headers,
        ),
        201,
    )


def _waiting_for_a_slot(
    client: TestClient, world: ApiWorld, connector: WebSocketTestSession
) -> str:
    """A Run of the world's annotation Workflow whose agent turn the host's PC has no free slot
    for (X-2): the connector turns it down for now, so it waits and says so."""
    bindings = at(facts_of(world.thread_body), "bindings")
    run = _started(
        client,
        world,
        key="run4",
        title="Annotate entry 1/1",
        workflow=str(workflow_of(world.thread_body)),
        version=str(at(bindings, "content_version")),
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
    return run


def _check_staged(
    client: TestClient, world: ApiWorld, *, run1: str, run2: str, run3: str, run4: str
) -> None:
    """Each Run reads as the screenshots need it, from module C's own projection (Sol c2, C2-02)."""

    def facts(thread_id: str) -> dict[str, JsonValue]:
        found = at(_ok(client.get(f"/api/threads/{thread_id}", headers=world.headers)), "facts")
        assert isinstance(found, dict)
        return found

    assert at(facts(run1), "projection", "open_human_step", "step_key") == "confirm"
    # A live Run's request: its writers', so another member's list names its host (4 Nov).
    assert at(facts(run1), "projection", "open_human_step", "audience") == "participants"
    assert at(facts(run2), "projection", "workflow", "completed") is True
    # Run 3 stopped part way: nothing asked, open or running; its agent step waits to be started.
    stopped = facts(run3)
    projection, detail = at(stopped, "projection"), at(stopped, "detail")
    assert isinstance(projection, dict)
    assert isinstance(detail, dict)
    assert projection.get("open_human_step") is None
    assert detail.get("open_turn") is None
    assert not detail.get("open_runs")
    groups, steps = detail["groups"], detail["steps"]
    assert isinstance(groups, list)
    assert isinstance(steps, list)
    (check,) = (group for group in groups if at(group, "group_key") == "check")
    (annotate,) = (step for step in steps if at(step, "step_key") == "check.annotate")
    assert (at(check, "settled_steps"), at(check, "steps")) == (1, 2)
    assert at(annotate, "display_state") == at(check, "display_state") == "ready"
    # Run 4's step waits for a slot: C shows `slot`, never running (PK-2 T5).
    assert at(facts(run4), "projection", "current_step", "display_state") == "slot"


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    admin = signed_in(DmwApiClient(TestClientTransport(client)), ada)
    konrad = approved_member(admin, KONRAD, Membership(world.project_id, ProjectRole.CONTRIBUTOR))
    # Accepting an invitation may leave its session in the test client's jar; the stage goes on
    # as the administrator, by her bearer token alone.
    client.cookies.clear()
    check, sign_off, content_version = _publish(client, world)
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        accept_turn(connector, start)
        connector.send_text(
            message(
                "turn.finished",
                finished_payload(
                    str(start["turn_id"]), answer="The entry asks for a benefice in Sonstwo."
                ),
            )
        )
        receive_until(connector, "turn.finished.ack")
        run1 = _started(
            client,
            world,
            key="run1",
            title="Check entry 1/1",
            workflow=check,
            version=content_version,
        )
        _answer_waiting(client, world, run1, "It asks for a benefice in Sonstwo.")
        run3 = _started(
            client,
            world,
            key="run3",
            title="Check and sign off entry 1/1",
            workflow=sign_off,
            version=content_version,
        )
        _answer_waiting(client, world, run3, "Read; the dispensation is still to check.")
        run4 = _waiting_for_a_slot(client, world, connector)
    run2 = world.thread_id
    _check_staged(client, world, run1=run1, run2=run2, run3=run3, run4=run4)
    pages = {
        "run1-graph": f"/threads/{run1}/graph",
        "run1": f"/threads/{run1}",
        "run2-graph": f"/threads/{run2}/graph",
        "run3-graph": f"/threads/{run3}/graph",
        "run4-graph": f"/threads/{run4}/graph",
        "run4": f"/threads/{run4}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada, "contributor": konrad}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
