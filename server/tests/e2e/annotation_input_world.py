"""Fictional Runs whose step reads "Annotated entries", an annotations input a person fills by
picking a reviewed annotation set (#230, design A), staged for `just sandbox walk`.

    python -m tests.e2e.annotation_input_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM: a one-step Workflow whose
agent step requires "Annotated entries", merged into the project's content, and two merged
annotation sets on the world's one entry: one made with the label list version the content holds
(it fits) and one naming another version of that label list (module B refuses it). Pages:
- `start`: the start form of that Workflow on the entry, where the input is asked;
- `open`: a Run of it, stopped before agent steps, whose step waits for the input;
- `failed`: a Run whose host ran the step by hand with the fitting set, and whose agent turn
  failed, so Try again offers the same pick.
Staging checks that the read lists the fitting set first and the other with its fit, and that
the failed step's plan keeps the pick. Fictional people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from urllib.parse import urlencode

from dmw.content.public.process import StepContent, step_declarations
from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.run_inputs_world import _commit, _create, _named, _started
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import (
    LABELS,
    annotation_step,
    finished_payload,
    one_step_workflow,
)

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

PROMPT: Final = "Annotated entries:\n{evidence}\n\nLabels:\n{labels}\n\nThe entry:\n{document}\n"
WORKFLOW_NAME: Final = "Draft from annotated entries"
ANNOTATIONS: Final[list[JsonValue]] = [
    {"label": "person", "quote": "Hiltrud Erdacht", "note": ""},
    {"label": "place", "quote": "Irgendwo", "note": ""},
]
OTHER_LABEL_LIST_VERSION: Final = "9" * 40
"""A fictional earlier version of the label list, which the content no longer holds."""


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    workflow, labels = _publish(client, world)
    document = str(at(facts_of(world.thread_body), "bindings", "subject"))
    fitting = _merge_set(client, world, document, labels, "Annotations of 1/1")
    other = f"{labels.split('@')[0]}@{OTHER_LABEL_LIST_VERSION}"
    refused = _merge_set(client, world, document, other, "Annotations of 1/1, earlier labels")
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    version = str(content["latest_version"])
    _check_choices(client, world, version, fitting, refused)
    with connected_connector(world) as connector:
        open_run = _started(
            client, world, "Draft 1/1, annotations open", workflow, version, filled=False
        )
        failed_run = _started(
            client, world, "Draft 1/1, run by hand", workflow, version, filled=False
        )
        _run_and_fail(client, world, connector, failed_run, fitting)
    pages = {
        "start": _start_page(world, workflow, version, document),
        "open": f"/threads/{open_run}",
        "failed": f"/threads/{failed_run}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": administrator(world)}, pages)


def _publish(client: TestClient, world: ApiWorld) -> tuple[str, str]:
    """The Workflow, merged, and the label list version it reads."""
    view = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={
                "title": "Add a fictional step that reads annotated entries",
                "edits": [
                    _create({"kind": "prompt", "name": "Draft from evidence", "text": PROMPT}),
                    _create(LABELS.model_dump(mode="json")),
                ],
            },
            headers=world.headers,
        ),
        201,
    )
    change_set = str(at(view, "change_set", "change_set_id"))
    labels = _named(view, str(LABELS.name))
    step = annotation_step(
        _named(view, "Draft from evidence"), labels.split("@")[0], required=False
    )
    definition = step.model_dump(mode="json")["definition"]
    assert isinstance(definition, dict)
    definition["name"] = "Draft from the annotated entries"
    derived = step_declarations(
        StepContent.model_validate({"kind": "step", "definition": definition}).definition, None
    ).inputs
    placeholders = definition["placeholders"]
    assert isinstance(placeholders, dict)
    definition["placeholders"] = {
        **placeholders,
        "evidence": {"source": "input", "input": "evidence"},
    }
    definition["inputs"] = {"evidence": {"accepts": ["annotations"], "required": False}}
    definition["declared_inputs"] = [
        *(item.model_dump(mode="json") for item in derived),
        {
            "name": "evidence",
            "accepts": [{"type": "https://w3id.org/hisqu/dmw/process#Annotation", "many": True}],
            "required": True,
            "label": "Annotated entries",
            "description": "The entry's reviewed annotations.",
        },
    ]
    view = _commit(
        client, world, change_set, view, [_create({"kind": "step", "definition": definition})]
    )
    pipeline = one_step_workflow(
        _named(view, "Draft from the annotated entries"), start="automatic"
    ).model_dump(mode="json")
    pipeline["name"] = WORKFLOW_NAME
    view = _commit(client, world, change_set, view, [_create(pipeline)])
    _merge(client, world, change_set, str(view["head"]))
    return _named(view, WORKFLOW_NAME), labels


def _merge_set(
    client: TestClient, world: ApiWorld, document: str, label_list: str, name: str
) -> str:
    """A curator's merged annotation set on the entry, made with `label_list`: its version."""
    artifact: JsonValue = {
        "kind": "artifact",
        "name": name,
        "media_type": "application/json",
        "schema": "dmw-annotation-set/1",
        "derived_from": [document],
        "content": {"document": document, "label_list": label_list, "annotations": ANNOTATIONS},
    }
    proposed = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={"title": name, "edits": [_create(artifact)]},
            headers=world.headers,
        ),
        201,
    )
    _merge(client, world, str(at(proposed, "change_set", "change_set_id")), str(proposed["head"]))
    return _named(proposed, name)


def _merge(client: TestClient, world: ApiWorld, change_set: str, head: str) -> None:
    reviewed = f"/api/content/change-sets/{change_set}"
    _ok(
        client.post(
            f"{reviewed}/decisions",
            json={"kind": "approve", "reviewed_head": head},
            headers=world.headers,
        )
    )
    merge = {"reviewed_head": head, "reason": "Fictional annotations for the #230 walk."}
    _ok(client.post(f"{reviewed}/merge", json=merge, headers=world.headers))


def _check_choices(
    client: TestClient, world: ApiWorld, version: str, fitting: str, refused: str
) -> None:
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    listed = _ok(
        client.post(
            f"/api/projects/{world.project_id}/threads/annotation-sets",
            json={"bindings": {**bindings, "content_version": version}},
            headers=world.headers,
        )
    )
    fits = [(at(item, "reference"), at(item, "fit")) for item in each(listed, "items")]
    assert fits == [(fitting, "fits"), (refused, "other_label_list")], fits


def _run_and_fail(
    client: TestClient,
    world: ApiWorld,
    connector: WebSocketTestSession,
    thread_id: str,
    picked: str,
) -> None:
    """The host runs the step with `picked`, and the agent turn fails; the plan keeps the pick."""
    _ok(
        client.post(
            f"/api/threads/{thread_id}/turns",
            json={
                "kind": "step",
                "step_key": "annotate",
                "input_values": {"evidence": picked},
                "client_request_id": "run-by-hand",
            },
            headers=world.headers,
        ),
        201,
    )
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    accept_turn(connector, start)
    connector.send_text(
        message("turn.finished", finished_payload(str(start["turn_id"]), outcome="failed"))
    )
    receive_until(connector, "turn.finished.ack")
    read = client.post(f"/api/threads/{thread_id}/step-plans", json={}, headers=world.headers)
    assert read.status_code == 200, read.text
    (plan,) = read.json()
    (evidence,) = (item for item in plan["inputs"] if item["name"] == "evidence")
    assert evidence["value"] == picked, evidence


def _start_page(world: ApiWorld, workflow: str, version: str, document: str) -> str:
    """The start form of the Workflow on the entry (WA-11's address)."""
    facts = facts_of(world.thread_body)
    document_id, document_version = document.split("@")
    intent = {
        "kind": "run",
        "projectId": world.project_id,
        "returnTo": None,
        "workflow": workflow,
        "contentVersion": version,
        "entries": [
            {"document": {"documentId": document_id, "version": document_version}, "label": "1/1"}
        ],
        "corpusVersion": str(at(facts, "bindings", "corpus_version")),
    }
    return "/threads/new?" + urlencode({"intent": compact_json_text(intent), "request": "walk-230"})


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
