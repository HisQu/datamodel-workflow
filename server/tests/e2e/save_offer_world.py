"""Three finished Runs for the walks of "Create a process schema from this Run" (reviews.md R-8),
staged for `just sandbox walk`:

    python -m tests.e2e.save_offer_world --sandbox-stage
    python -m tests.e2e.save_offer_world --sandbox-after

- "tool-run": its one step ran the built-in checks: a tool step's run is no step a save takes;
- "agent-run": its agent's turn marked a Person and a Place and finished;
- "hand-filled": a person wrote notes, then compared them by a focus they typed in.
After a walk, `--sandbox-after` reads each saved Workflow's file and keeps what it asks for.
Ada Fictional administers the project and hosts them. Fictional people and texts only.
"""

from __future__ import annotations

import json
import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import readable_json_bytes
from tests.api.routes.threads.test_requested_builtin_turns import _checks_on_request, _run
from tests.api.threads_setup import _ok, build_api_world, connected_connector
from tests.e2e.run_actions_world import _annotated, _started
from tests.e2e.run_inputs_world import _commit, _create, _named
from tests.e2e.sandbox_seed import AFTER_FLAG, Seed, administrator, after_walk, staged_in_process
from tests.support import at, each
from tests.threads.process_support import use, workflow

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld
    from tests.e2e.sandbox_seed import ApiSession

FOCUS: Final = "Only the harbours north of Sonstwo"
COMPARE: Final = "Compare the notes on the harbours of Sonstwo"


def checked_run(world: ApiWorld) -> str:
    """A Run whose one step, a built-in tool's, completed."""
    workflow, version = _checks_on_request(world)
    thread_id = _started(
        world.client, world, key="checks", title="Check once", workflow=workflow, version=version
    )
    assert _run(world, thread_id, "checks", "run-the-checks") is not None
    return thread_id


def _person_step(name: str, german: str, **labels: str) -> dict[str, JsonValue]:
    """A person step with a required text slot for each name of `labels`, its German label."""
    in_german: JsonValue = {
        "name": german,
        "description": "",
        "instructions": "Schreiben Sie eine Notiz.",
        "input_labels": dict(labels),
    }
    definition: JsonValue = {
        "kind": "human",
        "name": name,
        "description": "",
        "instructions": "Write a note.",
        "inputs": {slot: {"accepts": ["text"], "required": True} for slot in labels},
        "response": {"kind": "text"},
        "translations": {"de": in_german},
    }
    return _create({"kind": "step", "definition": definition})


def hand_filled_run(world: ApiWorld) -> str:
    """A finished Run of two person steps: the second read the first's answer as `note` and the
    `focus` its host typed in, which its Workflow asks for."""
    client, changes = world.client, f"/api/projects/{world.project_id}/content/change-sets"
    write = _person_step("Write a note", "Eine Notiz schreiben")
    german = "Die Notizen zu den Häfen von Sonstwo vergleichen"
    compare = _person_step(COMPARE, german, note="Notiz", focus="Schwerpunkt")
    made = {"title": "Add the fictional comparison", "edits": [write, compare]}
    view = _ok(client.post(changes, json=made, headers=world.headers), 201)
    wired: JsonValue = {"note": {"from_step": "write", "part": "comment"}}
    steps = [
        use("write", _named(view, "Write a note")),
        use("compare", _named(view, COMPARE), wired, start="on_request"),
    ]
    text: JsonValue = [{"type": "http://www.w3.org/2001/XMLSchema#string"}]
    asked: JsonValue = {
        "name": "focus",
        "accepts": text,
        "required": True,
        "label": "Focus",
        "description": "",
        "destination": "compare.focus",
    }
    process = {**workflow(steps).model_dump(mode="json"), "declared_inputs": [asked]}
    change_set = str(at(view, "change_set", "change_set_id"))
    view = _commit(client, world, change_set, view, [_create(process)])
    head = {"reviewed_head": view["head"]}
    for action, body in (
        ("decisions", {"kind": "approve", **head}),
        ("merge", {**head, "reason": "The fictional comparison."}),
    ):
        _ok(
            client.post(
                f"/api/content/change-sets/{change_set}/{action}", json=body, headers=world.headers
            )
        )
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    thread_id = _started(
        client,
        world,
        key="compare",
        title="Compare by a focus",
        workflow=_named(view, str(process["name"])),
        version=f"{content['collection_id']}@{view['head']}",
    )
    thread = f"/api/threads/{thread_id}"

    def answer(request: object) -> None:
        text = "Two fictional harbours."
        body = {"answers_entry": request, "comment": text, "client_request_id": f"a-{request}"}
        _ok(client.post(f"{thread}/human-inputs", json=body, headers=world.headers), 201)

    entries = _ok(client.get(f"{thread}/entries", headers=world.headers))["entries"]
    (waiting,) = (e for e in each(entries) if at(e, "payload", "kind") == "human_step_requested")
    answer(at(waiting, "number"))
    run = {"kind": "step", "step_key": "compare", "client_request_id": "compare"}
    given = {**run, "input_values": {"focus": FOCUS}}
    answer(_ok(client.post(f"{thread}/turns", json=given, headers=world.headers), 201)["number"])
    return thread_id


def saved_questions(world: ApiWorld | ApiSession, project_id: str) -> dict[str, list[object]]:
    """By title, the step inputs each saved Workflow's own file says it asks for."""
    found: dict[str, list[object]] = {}
    listed = world.client.get(
        f"/api/projects/{project_id}/content/change-sets", headers=world.headers
    )
    for change in listed.json():
        title = str(at(change, "title"))
        if title.startswith("Save as Workflow: "):
            path = f"/api/content/change-sets/{at(change, 'change_set_id')}"
            view = world.client.get(path, headers=world.headers).json()
            (made,) = (i for i in each(view, "items") if at(i, "kind") == "workflow")
            file = f"/api/content/items/{at(made, 'new')}/file"
            stored = json.loads(world.client.get(file, headers=world.headers).text)
            asked = stored.get("declared_inputs", [])
            found[title] = [at(item, "destination") for item in asked]
    return found


def _after(session: ApiSession, out: Path) -> None:
    """The English save left the note's maker out, the German one kept it."""
    projects = session.client.get("/api/projects", headers=session.headers).json()
    found = {
        title: asked
        for project in projects
        for title, asked in saved_questions(session, str(at(project, "id"))).items()
    }
    (out / "asked.json").write_bytes(readable_json_bytes(found))
    assert found == {
        "Save as Workflow: Compare by a new focus": ["compare.focus", "compare.note"],
        "Save as Workflow: Erneut vergleichen": ["compare.focus"],
    }


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    tool_run = checked_run(world)
    with connected_connector(world) as connector:
        agent_run = _annotated(world, connector)
    return Seed(
        {"administrator": administrator(world)},
        {
            "tool-run": f"/threads/{tool_run}",
            "agent-run": f"/threads/{agent_run}",
            "hand-filled": f"/threads/{hand_filled_run(world)}",
        },
    )


if __name__ == "__main__":
    sys.exit(after_walk(_after) if AFTER_FLAG in sys.argv else staged_in_process(_stage))
