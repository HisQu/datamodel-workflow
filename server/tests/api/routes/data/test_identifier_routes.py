"""Resolving the IRIs DMW issues over HTTP (K-4, M3-9-C12): browsers reach the contextual
view, machines get JSON or RDF, and a signed-out browser is handed to sign-in. Fictional
data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.routes.data.knowledge_world import annotated, ok
from tests.support import at

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_browser_iri_returns_contextual_view_while_machine_reads_stay_json(
    api_world: ApiWorld,
) -> None:
    # Spec: M3-9-C12 says explicit HTML navigation reaches the contextual DMW view.
    world = api_world
    annotated(world)
    # Find the actual recorded result instead of assuming an entry number.
    listing = ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    source = str(at(listing, "items", 0, "source"))
    thread, entry = source.split("#")
    path = f"/id/extractions/{thread}/{entry}"
    browser = world.client.get(
        path, headers={**world.headers, "Accept": "text/html"}, follow_redirects=False
    )
    assert browser.status_code == 303
    assert browser.headers["location"] == f"/data/extractions/{thread}/{entry}"
    machine = world.client.get(path, headers={**world.headers, "Accept": "application/json"})
    assert machine.status_code == 200
    assert machine.json()["kind"] == "extraction_graph"
    dataset = ok(
        world.client.post(
            f"/api/projects/{world.project_id}/datasets",
            headers=world.headers,
            json={
                "title": "Fictional release",
                "description": "",
                "licence": "CC0",
                "keywords": [],
            },
        ),
        201,
    )
    dataset_id = str(dataset["dataset_id"])
    browser_dataset = world.client.get(
        f"/id/datasets/{dataset_id}",
        headers={**world.headers, "Accept": "text/html"},
        follow_redirects=False,
    )
    assert browser_dataset.headers["location"] == f"/data/datasets/{dataset_id}"

    extraction = ok(
        world.client.get(f"/api/knowledge-data/extractions/{thread}/{entry}", headers=world.headers)
    )
    for reference, view in (
        (str(at(extraction, "facts", "document")), "sources"),
        (str(at(extraction, "facts", "label_list")), "items"),
    ):
        item, blob = reference.split("@")
        response = world.client.get(
            f"/id/items/{item}/versions/{blob}",
            headers={**world.headers, "Accept": "text/html,application/n-quads;q=0"},
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["location"] == f"/{view}/{item}%40{blob}"


def test_signed_out_html_iri_hands_off_to_login_and_machine_auth_stays_401(
    api_world: ApiWorld,
) -> None:
    # Spec C12: a missing session must preserve the browser destination through sign-in.
    world = api_world
    world.client.cookies.clear()
    path = f"/id/threads/{world.thread_id}"
    browser = world.client.get(path, headers={"Accept": "text/html"}, follow_redirects=False)
    assert browser.status_code == 303
    assert browser.headers["location"].startswith("/login?resolver_login=%2Fid%2Fthreads%2F")
    machine = world.client.get(path, headers={"Accept": "application/json"})
    assert machine.status_code == 401
    assert machine.json()["code"] == "authentication_required"
