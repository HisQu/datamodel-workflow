"""Fictional Runs stopped before their agent step, for the screenshots of F148, F149, O4 and Q1-A,
staged for `just sandbox walk`.

    python -m tests.e2e.run_inputs_world --sandbox-stage

Stages, into the database `DMW_LOCAL_CONFIGURATION_FILE` names, through every real module and a
fake connector, with no LLM:
- `stopped`: the one-step annotation Workflow of the API world, started again with "Stop before
  agent steps" on and its host's connector attached, so its agent step waits for Run with what it
  will send (O4, F148);
- `guided`: the same, with a step that also reads a guideline through the project's role
  `annotation_guideline`, which the project's bindings give a fictional guideline (Q1-A);
- `choosing`: the same, with a step whose prompt also reads a required focus picked among
  declared values, which nothing gives: it waits for that choice (#230/#231 review, P2-03).
Staging checks that each step waits and that its prompt parts are filled, prints the Runs' pages
and leaves the administrator and those pages to the walk (`tests/e2e/sandbox_seed.py`). Fictional
people and texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import StepContent, step_declarations
from dmw.kernel.json_forms import compact_json_text
from tests.api.threads_setup import _ok, build_api_world, connected_connector
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, facts_of
from tests.threads.fictional_threads import LABELS, annotation_step, one_step_workflow

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

GUIDELINE: Final = "Mark the people and places of the invented register. Mark names only."
GUIDED_PROMPT: Final = "Guideline:\n{guideline}\n\nLabels:\n{labels}\n\nThe entry:\n{document}\n"
CHOOSING_PROMPT: Final = "Mark the {focus} only.\n\nLabels:\n{labels}\n\nThe entry:\n{document}\n"


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    facts = facts_of(world.thread_body)
    workflow = at(facts, "projection", "workflow", "reference")
    guided_workflow, guided_version = _publish_guided(client, world)
    choosing_workflow, choosing_version = _publish_choosing(client, world)
    with connected_connector(world):
        stopped = _started(client, world, "Annotate entry 1/1, step by step", str(workflow), None)
        guided = _started(
            client,
            world,
            "Annotate entry 1/1 with the project's guideline",
            guided_workflow,
            guided_version,
        )
        choosing = _started(
            client,
            world,
            "Annotate entry 1/1 with a chosen focus",
            choosing_workflow,
            choosing_version,
            filled=False,
        )
    pages = {
        "stopped": f"/threads/{stopped}",
        "stopped-graph": f"/threads/{stopped}/graph",
        "guided": f"/threads/{guided}",
        "guided-graph": f"/threads/{guided}/graph",
        "choosing": f"/threads/{choosing}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": administrator(world)}, pages)


def _started(
    client: TestClient,
    world: ApiWorld,
    title: str,
    workflow: str,
    version: str | None,
    *,
    filled: bool = True,
) -> str:
    """A Run of `workflow` that stops before agent steps, attached, its step waiting with its
    prompt filled, or, not `filled`, for what it asks; `version`: the content version holding
    it, else the API world's."""
    facts = facts_of(world.thread_body)
    settings, bindings = facts["settings"], facts["bindings"]
    assert isinstance(settings, dict)
    assert isinstance(bindings, dict)
    started = _ok(
        client.post(
            f"/api/projects/{world.project_id}/threads",
            json={
                "title": title,
                "workflow": workflow,
                "bindings": bindings
                if version is None
                else {**bindings, "content_version": version},
                "settings": {**settings, "stop_before_agent_steps": True},
                "client_request_id": f"start-{len(title)}",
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
    current = at(
        _ok(client.get(f"/api/threads/{thread_id}", headers=world.headers)),
        "facts",
        "projection",
        "current_step",
    )
    if not filled:
        return thread_id
    assert at(current, "display_state") == "ready", current
    parts = _ok(
        client.post(
            f"/api/threads/{thread_id}/prompt-parts",
            json={"step_key": "annotate"},
            headers=world.headers,
        )
    )
    assert parts["prompt"] is not None, parts
    return thread_id


def _publish_guided(client: TestClient, world: ApiWorld) -> tuple[str, str]:
    """A guideline, the project's bindings giving it the role `annotation_guideline`, and a
    one-step Workflow whose step reads it by that role: the Workflow and the content version."""
    view = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={
                "title": "Add a fictional guideline and a step that reads it",
                "edits": [
                    _create(
                        {
                            "kind": "artifact",
                            "name": "Fictional annotation guideline",
                            "media_type": "text/markdown",
                            "schema": "markdown",
                            "derived_from": [],
                            "content": GUIDELINE,
                        }
                    ),
                    _create(
                        {
                            "kind": "prompt",
                            "name": "Annotate with the guideline",
                            "text": GUIDED_PROMPT,
                        }
                    ),
                    _create(LABELS.model_dump(mode="json")),
                ],
            },
            headers=world.headers,
        ),
        201,
    )
    change_set = str(at(view, "change_set", "change_set_id"))
    guideline = _named(view, "Fictional annotation guideline")
    prompt = _named(view, "Annotate with the guideline")
    labels = _named(view, str(LABELS.name)).split("@")[0]
    step = annotation_step(prompt, labels, required=False).model_dump(mode="json")
    definition = step["definition"]
    assert isinstance(definition, dict)
    placeholders = definition["placeholders"]
    assert isinstance(placeholders, dict)
    placeholders["guideline"] = {
        "source": "selector",
        "selector": {"kind": "item", "version": 1, "item": {"role": "annotation_guideline"}},
    }
    view = _commit(
        client,
        world,
        change_set,
        view,
        [
            _create(step),
            _create(
                {
                    "kind": "artifact",
                    "name": "Fictional bindings",
                    "media_type": "application/json",
                    "schema": "dmw-bindings/1",
                    "derived_from": [],
                    "content": {
                        "module": "project",
                        "libraries": {},
                        "roles": {"annotation_guideline": guideline.split("@")[0]},
                    },
                }
            ),
        ],
    )
    workflow = one_step_workflow(_named(view, "Annotate the entry"), start="automatic")
    pipeline = workflow.model_dump(mode="json")
    pipeline["name"] = "Annotate with the project's guideline"
    view = _commit(client, world, change_set, view, [_create(pipeline)])
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    return _named(
        view, "Annotate with the project's guideline"
    ), f"{content['collection_id']}@{view['head']}"


def _publish_choosing(
    client: TestClient, world: ApiWorld, *, scope: str = "document", merged: bool = False
) -> tuple[str, str]:
    """A one-step Workflow whose step's prompt reads a required focus, picked among the values
    its declared input names, and the subject at `scope` (`selection`: every entry), merged
    into the project's content where `merged` so a start lists it: the Workflow and the content
    version holding it."""
    view = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={
                "title": "Add a fictional step that asks for its focus",
                "edits": [
                    _create(
                        {"kind": "prompt", "name": "Annotate a focus", "text": CHOOSING_PROMPT}
                    ),
                    _create(LABELS.model_dump(mode="json")),
                ],
            },
            headers=world.headers,
        ),
        201,
    )
    change_set = str(at(view, "change_set", "change_set_id"))
    labels = _named(view, str(LABELS.name)).split("@")[0]
    step = annotation_step(_named(view, "Annotate a focus"), labels, required=False)
    definition = step.model_dump(mode="json")["definition"]
    assert isinstance(definition, dict)
    placeholders = definition["placeholders"]
    assert isinstance(placeholders, dict)
    definition["name"] = "Annotate the chosen focus"
    placeholders["document"] = {
        "source": "selector",
        "selector": {
            "kind": "subject_text",
            "version": 1,
            "scope": scope,
            "render": "numbered_segments",
        },
    }
    # The subject the step declares follows the scope it reads it at.
    scoped = StepContent.model_validate({"kind": "step", "definition": definition}).definition
    definition["placeholders"] = {**placeholders, "focus": {"source": "input", "input": "focus"}}
    # The slot is optional, so no Workflow binds it (W-7); the declared input asks for it.
    definition["inputs"] = {"focus": {"accepts": ["text"], "required": False}}
    derived = step_declarations(scoped, None).inputs
    definition["declared_inputs"] = [
        *(item.model_dump(mode="json") for item in derived),
        {
            "name": "focus",
            "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
            "required": True,
            "label": "Focus",
            "description": "What the step marks in the entry.",
            "parameter": {"type": "enum", "values": ["people", "places"]},
        },
    ]
    step_item: JsonValue = {"kind": "step", "definition": definition}
    view = _commit(client, world, change_set, view, [_create(step_item)])
    workflow = one_step_workflow(_named(view, "Annotate the chosen focus"), start="automatic")
    pipeline = workflow.model_dump(mode="json")
    pipeline["name"] = "Annotate a chosen focus"
    view = _commit(client, world, change_set, view, [_create(pipeline)])
    if merged:
        # The merge moves the project's head to the change set's: the version stays the same.
        reviewed, head = f"/api/content/change-sets/{change_set}", {"reviewed_head": view["head"]}
        decision = {"kind": "approve", **head}
        _ok(client.post(f"{reviewed}/decisions", json=decision, headers=world.headers))
        merge = {**head, "reason": "The fictional focus Workflow."}
        _ok(client.post(f"{reviewed}/merge", json=merge, headers=world.headers))
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    return _named(view, "Annotate a chosen focus"), f"{content['collection_id']}@{view['head']}"


def _create(content: JsonValue) -> dict[str, JsonValue]:
    return {"operation": "create", "content": content}


def _commit(
    client: TestClient,
    world: ApiWorld,
    change_set: str,
    view: dict[str, JsonValue],
    edits: list[dict[str, JsonValue]],
) -> dict[str, JsonValue]:
    return _ok(
        client.post(
            f"/api/content/change-sets/{change_set}/commits",
            json={"expected_head": view["head"], "edits": edits},
            headers=world.headers,
        )
    )


def _named(view: dict[str, JsonValue], name: str) -> str:
    """The new version of the change set's item called `name`."""
    items = view["items"]
    assert isinstance(items, list)
    (reference,) = (
        item["new"] for item in items if isinstance(item, dict) and item.get("name") == name
    )
    return str(reference)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
