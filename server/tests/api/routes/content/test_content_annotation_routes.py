"""Content annotations into a change set over HTTP (Q-43): a fake connector annotates the
invented entry with a step whose output goes to `content_change_set`, and the change set
and its artifact are named after the document's key, not its ID. Fictional texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.kernel.json_forms import compact_json_text
from tests.api.routes.data.knowledge_world import annotated as _annotated
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.threads_setup import (
    ENTRY,
    SERVER_ORIGIN,
    ApiWorld,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import (
    THREADS_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.support import at
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=THREADS_TEST_DATABASE_PREFIX,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client, annotation_destination="content_change_set")
    finally:
        drop_test_database(settings)


def test_an_annotation_change_set_names_the_document_by_its_key(api_world: ApiWorld) -> None:
    world = api_world
    _annotated(world)

    listed = world.client.get(
        f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers
    )
    assert listed.status_code == 200, listed.text
    title = "Annotations of 1/1, from step annotate"
    proposed = [change_set for change_set in listed.json() if at(change_set, "title") == title]
    assert len(proposed) == 1, [at(change_set, "title") for change_set in listed.json()]
    view = world.client.get(
        f"/api/content/change-sets/{at(proposed[0], 'change_set_id')}", headers=world.headers
    )
    assert view.status_code == 200, view.text
    assert '"Annotations of 1/1"' in compact_json_text(view.json())


def test_segment_annotation_artifact_keeps_subject_provenance_and_document_offsets(
    api_world: ApiWorld,
) -> None:
    world = api_world
    bindings = world.thread_body["bindings"]
    assert isinstance(bindings, dict)
    subject = f"{bindings['subject']}#subentry.1"
    started = world.client.post(
        f"/api/projects/{world.project_id}/threads",
        headers=world.headers,
        json={
            "title": "One petition",
            "workflow": world.thread_body["workflow"],
            "bindings": {**bindings, "subject": subject},
            "settings": world.thread_body["settings"],
            "client_request_id": "segment-artifact",
        },
    )
    assert started.status_code == 201, started.text
    world.thread_body = started.json()
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        connector.send_text(
            message("turn.accepted", {"turn_id": start["turn_id"], "attempt": start["attempt"]})
        )
        accepted = _tool(
            world,
            str(at(start, "mcp", "token")),
            "submit_annotations",
            {"annotations": [{"segment_path": "subentry.1", "quote": "Sonstwo", "label": "place"}]},
        )
        assert accepted["isError"] is False, accepted
        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")
    listed = world.client.get(
        f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers
    ).json()
    proposal = next(c for c in listed if c["title"] == "Annotations of 1/1, from step annotate")
    view = world.client.get(
        f"/api/content/change-sets/{proposal['change_set_id']}", headers=world.headers
    ).json()
    artifact_ref = next(item["new"] for item in view["items"] if item["kind"] == "artifact")
    artifact = world.client.get(f"/api/content/items/{artifact_ref}", headers=world.headers).json()[
        "definition"
    ]
    assert subject in artifact["derived_from"]
    annotation = artifact["content"]["annotations"][0]
    assert annotation["segment"] == subject
    assert annotation["start"] == ENTRY.index("Sonstwo")
    assert ENTRY[annotation["start"] : annotation["end"]] == annotation["quote"]
