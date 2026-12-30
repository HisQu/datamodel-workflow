"""Five finished Runs for the walks of "Create a process schema from this Run" (reviews.md R-8),
staged for `just sandbox walk`:

    python -m tests.e2e.save_offer_world --sandbox-stage
    python -m tests.e2e.save_offer_world --sandbox-after

- "tool-run": its one step ran the built-in checks;
- "agent-run": its agent's turn marked a Person and a Place and finished;
- "hand-filled": a person wrote notes, then compared them by a focus they typed in;
- "weighed": a tool weighed a person's remark, then one its host typed in;
- "valued": a person's brief and two weighings, each with values its host set, then a reply.
After a walk, `--sandbox-after` reads each saved Workflow's file and keeps what it asks for.
Ada Fictional administers the project and hosts them. Fictional people and texts only.
"""

from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from typing import TYPE_CHECKING, Final

from dmw.content.process.tools import parse_tool
from dmw.kernel.json_forms import compact_json_text, readable_json_bytes
from dmw.threads.protocol.features import SERVER_FEATURES
from tests.api.library_extraction import finish_tool
from tests.api.routes.threads.test_requested_builtin_turns import _checks_on_request, _run
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.process.test_saved_kept_defaults import SCALES
from tests.e2e.acceptance_demo import as_object
from tests.e2e.run_actions_world import _annotated, _started
from tests.e2e.run_inputs_world import _commit, _create, _named
from tests.e2e.sandbox_seed import AFTER_FLAG, Seed, administrator, after_walk, staged_in_process
from tests.support import at, each
from tests.threads.fictional_threads import finished_payload
from tests.threads.process_support import tool_step, use, workflow

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld
    from tests.e2e.sandbox_seed import ApiSession

FOCUS: Final = "Only the harbours north of Sonstwo"
COMPARE: Final = "Compare the notes on the harbours of Sonstwo"
LONG: Final = "The-harbours-of-Sonstwo-and-Valdoria-as-the-invented-register-of-1612-names-them"
"""80 characters with no place to break: the longest text a save keeps."""
_NOTE: Final[JsonValue] = {"compare.note": "write.comment"}
_WEIGHED: Final[JsonValue] = {
    "asks": ["weigh_again.remark"],
    "wires": {"weigh.remark": "write.comment"},
}
_KEPT: Final[JsonValue] = {
    "asks": [
        f'brief.focus = "{LONG}"',
        "brief.tone",
        "weigh.remark",
        f'weigh_again.remark = "{FOCUS}"',
        "weigh.limit = 0",
        "weigh.strict = false",
    ],
    "wires": {},
}
SAVED: Final[dict[str, dict[str, JsonValue]]] = {
    "save-open-inputs": {
        "Compare by a new focus": {"asks": ["compare.focus", "compare.note"], "wires": {}},
        "Erneut vergleichen": {"asks": ["compare.focus"], "wires": _NOTE},
    },
    "save-tool-steps": {"Compare by a focus": _WEIGHED, "Erneut wiegen": _WEIGHED},
    "save-keep-defaults": {"Weigh by these values": _KEPT, "Mit diesen Werten wiegen": _KEPT},
}
"""What each walk saves, by the name it gives it: its inputs, a kept value beside its own, and the
wires."""


def checked_run(world: ApiWorld) -> str:
    """A Run whose one step, a built-in tool's, completed."""
    workflow, version = _checks_on_request(world)
    thread_id = _started(
        world.client, world, key="checks", title="Check once", workflow=workflow, version=version
    )
    assert _run(world, thread_id, "checks", "run-the-checks") is not None
    return thread_id


def _person_step(
    name: str, german: str, *, optional: str = "", **labels: str
) -> dict[str, JsonValue]:
    """A person step with a text slot for each name of `labels`, its German label; required but
    for `optional`."""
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
        "inputs": {slot: {"accepts": ["text"], "required": slot != optional} for slot in labels},
        "response": {"kind": "text"},
        "translations": {"de": in_german},
    }
    return _create({"kind": "step", "definition": definition})


def hand_filled_run(world: ApiWorld) -> str:
    """A finished Run of two person steps: the second read the first's answer as `note` and the
    `focus` its host typed in, which its Workflow asks for."""
    write = _person_step("Write a note", "Eine Notiz schreiben")
    german = "Die Notizen zu den Häfen von Sonstwo vergleichen"
    compare = _person_step(COMPARE, german, note="Notiz", focus="Schwerpunkt")
    view = _proposed(world, "Add the fictional comparison", [write, compare])
    wired: JsonValue = {"note": {"from_step": "write", "part": "comment"}}
    steps = [
        use("write", _named(view, "Write a note")),
        use("compare", _named(view, COMPARE), wired, start="on_request"),
    ]
    thread_id = _run_of(world, view, "Compare by a focus", steps, "compare.focus")
    _answer(world, thread_id)
    _ask(world, thread_id, "compare", focus=FOCUS)
    _answer(world, thread_id)
    return thread_id


def weighed_run(world: ApiWorld) -> tuple[str, str]:
    """A finished Run whose tool step weighed a person's remark, and the same step again, under
    another key, one its host typed in; and that step."""
    tool = _create(parse_tool(SCALES.encode()).content.model_dump(mode="json"))
    write = _person_step("Write a remark", "Eine Bemerkung schreiben")
    view = _proposed(world, "Add the fictional scales", [tool, write])
    definition = tool_step(
        _named(view, "weigh_a_remark"),
        name="Weigh the remark",
        inputs={"said": {"source": "input", "input": "remark"}},
        input_slots={"remark": {"accepts": ["text"], "required": True}},
    ).model_dump(mode="json")
    german: JsonValue = {
        "name": "Die Bemerkung abwägen",
        "description": "",
        "input_labels": {"remark": "Bemerkung"},
    }
    definition["definition"]["translations"] = {"de": german}
    weigh = _commit(world.client, world, _change_set(view), view, [_create(definition)])
    pinned = _named(weigh, "Weigh the remark")
    wired: JsonValue = {"remark": {"from_step": "write", "part": "comment"}}
    steps = [
        use("write", _named(view, "Write a remark")),
        use("weigh", pinned, wired, start="on_request"),
        use("weigh_again", pinned, start="on_request"),
    ]
    thread_id = _run_of(world, weigh, "Weigh two remarks", steps, "weigh_again.remark")
    _answer(world, thread_id)
    with _attached(world, thread_id) as connector:
        _weigh(world, connector, thread_id, "weigh")
        _weigh(world, connector, thread_id, "weigh_again", remark=FOCUS)
    return thread_id, pinned


def valued_run(world: ApiWorld, weigh: str) -> str:
    """A finished Run of a person's brief, one of its texts too long to keep, and two weighings
    by the step `weigh`, each with a remark and three settings of its own; then a reply."""
    labels = {"focus": "Schwerpunkt", "tone": "Ton", "aside": "Randnotiz"}
    brief = _person_step("Write a brief", "Einen Auftrag schreiben", optional="aside", **labels)
    view = _proposed(world, "Add the fictional brief", [brief])
    steps = [
        use("brief", _named(view, "Write a brief"), start="on_request"),
        use("weigh", weigh, start="on_request"),
        use("weigh_again", weigh, start="on_request"),
    ]
    asks = ("brief.focus", "brief.tone", "weigh.remark", "weigh_again.remark")
    thread_id = _run_of(world, view, "Weigh by a brief", steps, *asks)
    _ask(world, thread_id, "brief", focus=LONG, tone="Calm", aside=f"{LONG}.")
    _answer(world, thread_id)
    with _attached(world, thread_id) as connector:
        for step, remark in (("weigh", "Two harbours"), ("weigh_again", FOCUS)):
            settings: dict[str, JsonValue] = {"strict": False, "limit": 0, "scale": "very_coarse"}
            _weigh(world, connector, thread_id, step, remark=remark, **settings)
        thread = f"/api/threads/{thread_id}"
        said: JsonValue = {"text": "Name the invented harbours.", "client_request_id": "said"}
        _ok(world.client.post(f"{thread}/messages", json=said, headers=world.headers), 201)
        reply: JsonValue = {"kind": "reply", "client_request_id": "reply"}
        _ok(world.client.post(f"{thread}/turns", json=reply, headers=world.headers), 201)
        start = as_object(receive_until(connector, "turn.start")["payload"])
        accept_turn(connector, start)
        finished = finished_payload(str(start["turn_id"]), answer="Sonstwo and Valdoria.")
        connector.send_text(message("turn.finished", finished))
        receive_until(connector, "turn.finished.ack")
    return thread_id


@contextmanager
def _attached(world: ApiWorld, thread_id: str) -> Iterator[WebSocketTestSession]:
    with connected_connector(world, sorted(SERVER_FEATURES)) as connector:
        attach = {"connector_id": world.connector_id}
        path = f"/api/threads/{thread_id}/attach"
        _ok(world.client.post(path, json=attach, headers=world.headers))
        yield connector


def _weigh(
    world: ApiWorld,
    connector: WebSocketTestSession,
    thread_id: str,
    step: str,
    **given: JsonValue,
) -> None:
    _ask(world, thread_id, step, **given)
    start = as_object(receive_until(connector, "turn.start")["payload"])
    finish_tool(connector, start, {"note": "Weighed."})


def _change_set(view: dict[str, JsonValue]) -> str:
    return str(at(view, "change_set", "change_set_id"))


def _proposed(world: ApiWorld, title: str, edits: list[JsonValue]) -> dict[str, JsonValue]:
    path = f"/api/projects/{world.project_id}/content/change-sets"
    body: JsonValue = {"title": title, "edits": edits}
    return _ok(world.client.post(path, json=body, headers=world.headers), 201)


def _run_of(
    world: ApiWorld, view: dict[str, JsonValue], title: str, steps: list[JsonValue], *asks: str
) -> str:
    """A Run of `steps` as a Workflow called `title`, which asks for the text inputs `asks`,
    merged with the change set `view` shows."""
    client, change_set = world.client, _change_set(view)
    asked: list[JsonValue] = [
        {
            "name": destination.replace(".", "_"),
            "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
            "required": True,
            "label": destination.partition(".")[2].capitalize(),
            "description": "",
            "destination": destination,
        }
        for destination in asks
    ]
    process = {**workflow(steps).model_dump(mode="json"), "name": title, "declared_inputs": asked}
    view = _commit(client, world, change_set, view, [_create(process)])
    head = {"reviewed_head": view["head"]}
    path = f"/api/content/change-sets/{change_set}"
    approve = {"kind": "approve", **head}
    _ok(client.post(f"{path}/decisions", json=approve, headers=world.headers))
    merge = {**head, "reason": "Fictional."}
    _ok(client.post(f"{path}/merge", json=merge, headers=world.headers))
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    version = f"{content['collection_id']}@{view['head']}"
    made = _named(view, title)
    return _started(client, world, key=asks[0], title=title, workflow=made, version=version)


def _ask(world: ApiWorld, thread_id: str, step: str, **given: JsonValue) -> None:
    run = {"kind": "step", "step_key": step, "client_request_id": step, "input_values": given}
    _ok(world.client.post(f"/api/threads/{thread_id}/turns", json=run, headers=world.headers), 201)


def _answer(world: ApiWorld, thread_id: str) -> None:
    """The Run's newest request to a person, answered."""
    thread = f"/api/threads/{thread_id}"
    entries = _ok(world.client.get(f"{thread}/entries", headers=world.headers))["entries"]
    asked = [e for e in each(entries) if at(e, "payload", "kind") == "human_step_requested"][-1]
    number = at(asked, "number")
    text = "Two fictional harbours."
    body = {"answers_entry": number, "comment": text, "client_request_id": f"a-{number}"}
    _ok(world.client.post(f"{thread}/human-inputs", json=body, headers=world.headers), 201)


def saved_questions(world: ApiWorld | ApiSession, project_id: str) -> dict[str, list[object]]:
    """By title, the step inputs each saved Workflow's own file lists, with their defaults."""
    return {title: _asks(file) for title, file in _saved_files(world, project_id).items()}


def _asks(file: dict[str, JsonValue]) -> list[object]:
    return [
        item["destination"]
        if item["default"] is None
        else f"{item['destination']} = {compact_json_text(item['default'])}"
        for item in map(as_object, each(file.get("declared_inputs", [])))
    ]


def _saved_files(world: ApiWorld | ApiSession, project_id: str) -> dict[str, dict[str, JsonValue]]:
    """By title, the file of each Workflow a save proposed."""
    found: dict[str, dict[str, JsonValue]] = {}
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
            found[title] = json.loads(world.client.get(file, headers=world.headers).text)
    return found


def _after(session: ApiSession, out: Path) -> None:
    """What each saved Workflow's file asks for and how it is wired, as the walks saved them."""
    projects = session.client.get("/api/projects", headers=session.headers).json()
    found = {
        title.removeprefix("Save as Workflow: "): {
            "asks": _asks(file),
            "wires": {
                f"{at(step, 'key')}.{slot}": f"{at(wire, 'from_step')}.{at(wire, 'part')}"
                for step in each(file, "steps")
                for slot, wire in as_object(at(step, "input_bindings")).items()
            },
        }
        for project in projects
        for title, file in _saved_files(session, str(at(project, "id"))).items()
    }
    (out / "asked.json").write_bytes(readable_json_bytes(found))
    expected = SAVED[out.parent.name]  # the walk's own folder; walks of one job share the stack
    assert {title: found.get(title) for title in expected} == expected
    assert found.keys() <= {title for saved in SAVED.values() for title in saved}


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    tool_run = checked_run(world)
    weighed, weigh = weighed_run(world)
    with connected_connector(world) as connector:
        agent_run = _annotated(world, connector)
    return Seed(
        {"administrator": administrator(world)},
        {
            "tool-run": f"/threads/{tool_run}",
            "agent-run": f"/threads/{agent_run}",
            "hand-filled": f"/threads/{hand_filled_run(world)}",
            "weighed": f"/threads/{weighed}",
            "valued": f"/threads/{valued_run(world, weigh)}",
        },
    )


if __name__ == "__main__":
    sys.exit(after_walk(_after) if AFTER_FLAG in sys.argv else staged_in_process(_stage))
