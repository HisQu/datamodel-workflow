"""Spec: process-governance.md, "Reference scope" (M-3, JD-2): the item version a person names for a
Run's step is read if the Run's project holds it. The step's preview and the turn it sends give one
answer. Over HTTP with a fake connector; fictional projects and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.content.public.process import StepContent, TypeRef, ValueKind
from tests.api.connector_frames import receive_until
from tests.api.test_foreign_references import _assert_foreign, _project_b, _start_body
from tests.api.test_pinned_library_reads import _bindings, _merged
from tests.api.threads_setup import (
    EMAIL,
    SERVER_ORIGIN,
    ApiWorld,
    _commit,
    _new,
    _ok,
    build_api_world,
    connected_connector,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _log_in
from tests.support import at
from tests.threads.fictional_threads import annotation_step, one_step_workflow

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration


def test_a_run_reads_a_named_item_its_project_holds(tmp_path: Path) -> None:
    hub = f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
    settings = mongo_test_settings(tmp_path, extra_configuration=hub)
    try:
        with TestClient(create_app(settings)) as client:
            _names_items(build_api_world(client))
    finally:
        release_test_database(settings)


def _names_items(world: ApiWorld) -> None:
    client, headers = world.client, world.headers
    pinned, draft = _library_guide(world)
    run = f"/api/threads/{_run_following_a_guide(world)}"

    def preview(reference: str) -> dict[str, JsonValue]:
        asked: JsonValue = {"step_key": "annotate", "input_values": {"guide": reference}}
        return _ok(client.post(f"{run}/prompt-parts", json=asked, headers=headers))

    assert "Pinned words." in str(at(preview(pinned), "prompt"))
    outside = (draft, _project_b(world)["prompt"])
    for reference in outside:
        shown = preview(reference)
        assert (at(shown, "prompt"), at(shown, "parts", 0, "text")) == (None, None)
        assert at(shown, "parts", 0, "problem", "details") == {
            "resource_kind": "version_reference",
            "reference": reference,
        }

    with connected_connector(world) as connector:
        attach: JsonValue = {"connector_id": world.connector_id}
        _ok(client.post(f"{run}/attach", json=attach, headers=headers))
        for reference in (*outside, pinned):
            turn: JsonValue = {
                "kind": "step",
                "step_key": "annotate",
                "input_values": {"guide": reference},
                "client_request_id": f"turn-{reference[-8:]}",
            }
            answer = client.post(f"{run}/turns", json=turn, headers=headers)
            if reference in outside:
                _assert_foreign(answer)
        assert answer.status_code == 201, answer.text
        assert "Pinned words." in str(receive_until(connector, "turn.start"))


def _library_guide(world: ApiWorld) -> tuple[str, str]:
    """A library's guide at the version the world's project pins, and its draft."""
    client, headers = world.client, world.headers
    _, curator = _log_in(client, EMAIL)
    made = client.post("/api/projects", json={"name": "Fictional library"}, headers=headers)
    library = str(_ok(made, 201)["id"])
    guide: dict[str, JsonValue] = {"kind": "prompt", "name": "Guide", "text": "Pinned words."}
    created: dict[str, JsonValue] = {"operation": "create", "content": guide}
    view = _merged(client, headers, library, curator, [_bindings("library", {}), created])
    pinned = _new(view, "prompt")
    content = _ok(client.get(f"/api/projects/{library}/content", headers=headers))
    pin = _bindings("project", {library: str(content["latest_version"])})
    _merged(client, headers, world.project_id, curator, [pin])
    revised: JsonValue = {
        "operation": "replace",
        "item_id": pinned.split("@")[0],
        "content": {**guide, "text": "Draft words."},
    }
    return pinned, _new(_proposed(world, library, revised), "prompt")


def _proposed(world: ApiWorld, project_id: str, edit: JsonValue) -> dict[str, JsonValue]:
    changes = f"/api/projects/{project_id}/content/change-sets"
    body: JsonValue = {"title": "A fictional change", "edits": [edit]}
    return _ok(world.client.post(changes, json=body, headers=world.headers), 201)


def _run_following_a_guide(world: ApiWorld) -> str:
    """A Run whose step reads a guide, its own unless the Run names another; the step declares
    that the input takes text too."""
    client, headers = world.client, world.headers
    guide: JsonValue = {"kind": "prompt", "name": "Follow", "text": "Follow this:\n{guide}"}
    view = _proposed(world, world.project_id, {"operation": "create", "content": guide})
    prompt, change = _new(view, "prompt"), str(at(view, "change_set", "change_set_id"))
    selector = {"kind": "item", "version": 1, "item": {"item": prompt.split("@")[0]}}
    annotating = annotation_step(prompt, prompt.split("@")[0], required=False).definition
    step = StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                **annotating.model_dump(mode="json"),
                "placeholders": {"guide": {"source": "selector", "selector": selector}},
                "output": {"kind": "text"},
                "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                "declared_inputs": [
                    {
                        "name": "guide",
                        "accepts": [
                            TypeRef.of_stored(ValueKind.TEXT).model_dump(mode="json"),
                            TypeRef.of_stored(ValueKind.ITEM).model_dump(mode="json"),
                        ],
                        "required": False,
                        "label": "Guide",
                        "description": "",
                    }
                ],
            },
        }
    )
    view, reference = _commit(client, headers, change, view, step)
    workflow = one_step_workflow(reference, start="on_request")
    view, pipeline = _commit(client, headers, change, view, workflow)
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=headers))
    bindings: JsonValue = {
        "content_version": f"{content['collection_id']}@{view['head']}",
        "corpus_version": None,
        "subject": None,
    }
    body = _start_body(world, workflow=pipeline, bindings=bindings)
    started = client.post(f"/api/projects/{world.project_id}/threads", json=body, headers=headers)
    return str(_ok(started, 201)["thread_id"])
