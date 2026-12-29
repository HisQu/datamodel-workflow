"""Batch runs over HTTP: preview a scope, plan, start on the starter's connector, watch the
progress and the items, and the refusals (FR-WF-5). Fictional register entries only."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.threads_setup import (
    SERVER_ORIGIN,
    ApiWorld,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.support import at, facts_of, workflow_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _plan_body(world: ApiWorld, *, scope: dict[str, JsonValue]) -> dict[str, JsonValue]:
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    return {
        "title": "Fictional batch",
        "workflow": workflow_of(world.thread_body),
        "content_version": bindings["content_version"],
        "corpus_version": bindings["corpus_version"],
        "scope": scope,
        "settings": {
            "concurrency": 2,
            "human_steps": "queue",
            "change_sets": {"mode": "per_item"},
        },
        "thread_settings": facts_of(world.thread_body)["settings"],
        "connector_id": world.connector_id,
        "client_request_id": "fictional-batch",
    }


def _batch(world: ApiWorld, batch_id: str) -> dict[str, JsonValue]:
    response = world.client.get(f"/api/batches/{batch_id}", headers=world.headers)
    assert response.status_code == 200, response.text
    body: dict[str, JsonValue] = response.json()
    return body


def test_a_batch_runs_on_the_starters_connector_and_reports_its_progress(
    api_world: ApiWorld,
) -> None:
    world = api_world
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    with connected_connector(world) as connector:
        preview = world.client.post(
            f"/api/projects/{world.project_id}/batches/scope-preview",
            headers=world.headers,
            json={
                "corpus_version": bindings["corpus_version"],
                "scope": {"corpus": "bound"},
                "workflow": workflow_of(world.thread_body),
                "content_version": bindings["content_version"],
            },
        )
        assert preview.status_code == 200, preview.text
        assert at(preview.json(), "unit_count") == 1
        assert at(preview.json(), "units", 0, "document_key") == "1/1"
        assert at(preview.json(), "workflow_takes_units") is True

        planned = world.client.post(
            f"/api/projects/{world.project_id}/batches",
            headers=world.headers,
            json=_plan_body(world, scope={"corpus": "bound"}),
        )
        assert planned.status_code == 201, planned.text
        batch_id = str(at(planned.json(), "batch_id"))
        assert at(planned.json(), "state") == "planned"
        again = world.client.post(
            f"/api/projects/{world.project_id}/batches",
            headers=world.headers,
            json=_plan_body(world, scope={"corpus": "bound"}),
        )
        assert at(again.json(), "batch_id") == batch_id, "planning is idempotent by key"

        started = world.client.post(f"/api/batches/{batch_id}/start", headers=world.headers)
        assert started.status_code == 200, started.text
        start = receive_until(connector, "turn.start")["payload"]
        assert isinstance(start, dict)
        turn_id = str(start["turn_id"])
        connector.send_text(message("turn.accepted", {"turn_id": turn_id, "attempt": 1}))
        connector.send_text(message("turn.finished", finished_payload(turn_id)))
        receive_until(connector, "turn.finished.ack")
        body = _batch(world, batch_id)
        for _poll in range(50):
            if body["state"] == "completed":
                break
            time.sleep(0.1)
            body = _batch(world, batch_id)

    assert body["state"] == "completed"
    assert at(body, "counts", "done") == 1
    assert at(body, "usage", "turns") == 1
    assert at(body, "usage", "input_tokens") == 120
    items = world.client.get(f"/api/batches/{batch_id}/items", headers=world.headers)
    assert items.status_code == 200, items.text
    (item,) = items.json()
    assert item["state"] == "done"
    assert item["thread_id"] is not None
    assert at(item, "turns", 0, "turn_id") == turn_id
    assert at(item, "turns", 0, "key") == f"batch:{batch_id}:0:1:annotate"
    _no_waiting_results_and_bulk_refusals(world, batch_id, str(item["thread_id"]))
    # One document run by itself is no batch in the project's list (#209 6.1).
    batches = f"/api/projects/{world.project_id}/batches"
    listed = world.client.get(batches, headers=world.headers).json()
    assert listed == {
        "total": 0,
        "own": {"waiting_for_human": 0, "paused": 0, "running": 0},
        "unfinished": [],
        "finished": [],
        "older": {"unfinished": False, "finished": False},
        "membership": listed["membership"],
    }
    for half in ({"before": batch_id, "group": "finished"}, {"group": "finished"}):
        refused = world.client.get(batches, params=half, headers=world.headers)
        assert refused.status_code == 422, "a page names its cursor whole"


def _no_waiting_results_and_bulk_refusals(world: ApiWorld, batch_id: str, run: str) -> None:
    """Spec: #100: a finished batch has no results waiting at an acceptance step; a decision
    together names two or more, of the batch's own Runs."""
    acceptances = f"/api/batches/{batch_id}/acceptances"
    waiting = world.client.get(acceptances, headers=world.headers)
    assert waiting.json() == {"results": [], "waiting_elsewhere": 0}, waiting.text
    chosen = {"thread_id": run, "request_entry": 3}
    elsewhere = {"thread_id": "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a", "request_entry": 3}
    decide = {"choice": "accept", "client_request_id": "fictional-bulk"}
    alone = world.client.post(
        acceptances, headers=world.headers, json={**decide, "results": [chosen]}
    )
    assert alone.status_code == 422, "one result is decided on its own"
    outside = world.client.post(
        acceptances, headers=world.headers, json={**decide, "results": [chosen, elsewhere]}
    )
    assert outside.status_code == 404, outside.text


def test_a_batch_from_a_preparation_runs_on_the_chosen_llm_with_the_start_defaults(
    api_world: ApiWorld,
) -> None:
    """Spec: SB-21 and F31: a batch started from a Run's preparation, without a vetted Run, sends
    only the LLM it chose; its children run on that LLM with a
    start's default profile. Without an LLM it is refused, as a batch with no route is."""
    world = api_world
    settings = facts_of(world.thread_body)["settings"]
    assert isinstance(settings, dict)
    body = {
        key: value
        for key, value in _plan_body(world, scope={"corpus": "bound"}).items()
        if key != "thread_settings"
    }
    with connected_connector(world) as connector:
        no_llm = world.client.post(
            f"/api/projects/{world.project_id}/batches",
            headers=world.headers,
            json={**body, "client_request_id": "fictional-no-llm"},
        )
        assert no_llm.status_code == 422, no_llm.text
        planned = world.client.post(
            f"/api/projects/{world.project_id}/batches",
            headers=world.headers,
            json={**body, "routes": {"route": settings["route"]}},
        )
        assert planned.status_code == 201, planned.text
        batch_id = str(at(planned.json(), "batch_id"))
        started = world.client.post(f"/api/batches/{batch_id}/start", headers=world.headers)
        assert started.status_code == 200, started.text
        start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    assert start["route"] == settings["route"]
    assert start["permission_profile"] == "dmw_tools_only"


def test_refusals_name_the_problem(api_world: ApiWorld) -> None:
    world = api_world
    empty = world.client.post(
        f"/api/projects/{world.project_id}/batches",
        headers=world.headers,
        json=_plan_body(world, scope={"metadata": {"volume": "none"}}),
    )
    assert empty.status_code == 404, "the connector has not reported yet"
    with connected_connector(world):
        nothing = world.client.post(
            f"/api/projects/{world.project_id}/batches",
            headers=world.headers,
            json=_plan_body(world, scope={"metadata": {"volume": "none"}}),
        )
        assert nothing.status_code == 422, nothing.text
        assert at(nothing.json(), "code") == "invalid_value"
        # Spec: Sol r1 on start-surface: a profile its PC lacks refuses a batch, as its turns are.
        body = _plan_body(world, scope={"corpus": "bound"})
        settings = body["thread_settings"]
        assert isinstance(settings, dict)
        absent = {**settings, "permission_profile": "fictional_absent_profile"}
        lacking = world.client.post(
            f"/api/projects/{world.project_id}/batches",
            headers=world.headers,
            json={**body, "thread_settings": absent},
        )
        assert lacking.status_code == 422, lacking.text
        assert at(lacking.json(), "details", "field") == "thread_settings.permission_profile"
    unknown_form = world.client.post(
        f"/api/projects/{world.project_id}/batches/scope-preview",
        headers=world.headers,
        json={"corpus_version": "x", "scope": {"items": {"kind": "prompt"}}},
    )
    assert unknown_form.status_code == 422
    missing = world.client.get(
        "/api/batches/0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a", headers=world.headers
    )
    assert missing.status_code == 404
