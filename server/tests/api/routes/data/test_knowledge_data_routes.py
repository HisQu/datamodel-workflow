"""Knowledge data over HTTP with every module real (M6): a fake connector annotates the
invented entry; module C hands the output to D with its recorded facts; only the label
list's curator accepts it, in its acceptance step (ADR-0026 slice 3a). Fictional people,
devices and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.routes.data.acceptance import add_acceptance_workflow, decide_in_review
from tests.api.routes.data.knowledge_world import IRI_BASE, annotated, member, ok
from tests.support import at, each

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_an_annotation_becomes_knowledge_data_that_only_its_curator_accepts(
    api_world: ApiWorld,
) -> None:
    world = api_world
    client = world.client
    annotated(world)

    listed = ok(
        client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    (summary,) = each(listed, "items")
    assert at(summary, "state") == "proposed"
    assert at(summary, "statements") == 2
    thread_id, entry = str(at(summary, "source")).split("#")
    path = f"/api/knowledge-data/extractions/{thread_id}/{entry}"
    extraction = ok(client.get(path, headers=world.headers))
    document = str(at(extraction, "facts", "document"))
    for statement in each(extraction, "statements"):
        assert str(at(statement, "segment")).startswith(f"{document}#")
        assert str(at(statement, "segment_iri")).startswith(f"{IRI_BASE}/items/")
    generation = at(extraction, "facts", "generation")
    assert at(generation, "route") == {"kind": "agent", "name": "fake", "requested_model": None}
    assert at(generation, "ran", "model") == "fake-model-a"
    assert at(generation, "step_key") == "annotate"
    assert at(extraction, "can_decide") is False

    decidable = f"/api/projects/{world.project_id}/knowledge-data/extractions?decidable=true"
    assert each(ok(client.get(decidable, headers=world.headers)), "items") == [], "no curator"
    denied = client.post(f"{path}/review", headers=world.headers)
    assert denied.status_code == 403, denied.text
    assert denied.json()["code"] == "permission_denied"
    administrator = str(
        at(ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id")
    )
    ok(
        client.post(
            f"/api/projects/{world.project_id}/curators",
            headers=world.headers,
            json={"user_id": administrator, "item_kind": "label_list", "item_id": None},
        ),
        201,
    )
    # ADR-0026 slice 3a, Q8: no route decides beside the acceptance step.
    gone = client.post(f"{path}/decisions", headers=world.headers, json={"kind": "accept"})
    assert gone.status_code in {404, 405}, gone.text
    # A8: what "Accept the knowledge data" offers to pick: this curator's undecided result.
    assert each(ok(client.get(decidable, headers=world.headers)), "items") == [summary]
    add_acceptance_workflow(client, world.headers, world.project_id, administrator)
    decide_in_review(client, world.headers, f"{thread_id}#{entry}")
    assert each(ok(client.get(decidable, headers=world.headers)), "items") == [], "decided"
    accepted = ok(client.get(path, headers=world.headers))
    assert at(accepted, "state") == "accepted"
    assert at(accepted, "decisions", 0, "curator") == administrator
    review = at(accepted, "review")
    assert review == ok(client.post(f"{path}/review", headers=world.headers)), "found again"

    reader, _ = member(
        world, "bo.reader@example.invalid", {"project_id": world.project_id, "role": "reader"}
    )
    outsider, _ = member(world, "cy.outsider@example.invalid", None)
    assert client.get(path, headers=reader).status_code == 200
    hidden = client.get(path, headers=outsider)
    assert (hidden.status_code, hidden.json()["code"]) == (404, "resource_not_found")
    refused = client.post(
        f"/api/projects/{world.project_id}/releases",
        headers=reader,
        json={
            "metadata": {"title": "Fictional register people", "licence": "CC-BY-4.0"},
            "members": [f"{thread_id}#{entry}"],
            "expected_latest_version": 0,
        },
    )
    assert refused.status_code == 403, refused.text
