"""The process graph through the API (process-governance.md PG-2), on the seeded example
project over MongoDB: the same bytes on every read, every seed Workflow in it, and
`read_project` required; its inferred and full variants. Fictional seed and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.graph.vocabulary import DMWP
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

RDF_TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
P_PLAN_PLAN: Final = "http://purl.org/net/p-plan#Plan"


@pytest.mark.mongo_integration
def test_the_process_graph_of_the_seeded_project_is_derived_on_every_read(
    client: TestClient,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    report = seed_processes(
        api, read_process_seed(SEED_DIRECTORY), project_name="Fictional graph", user=user
    )
    session = client.post(
        "/api/accounts/sessions",
        json={"email": CURATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    ).json()
    headers = {"Authorization": f"Bearer {session['session_token']}"}
    path = f"/api/projects/{report.project_id}/content/process-graph"

    first = client.get(path, headers=headers)
    second = client.get(path, headers={**headers, "Accept": "text/turtle"})

    assert first.status_code == 200, first.text
    assert first.headers["content-type"].startswith("application/n-triples")
    assert second.headers["content-type"].startswith("text/turtle")
    assert first.content == second.content
    workflows = first.text.count(f"{RDF_TYPE} <{DMWP.term('Workflow').value}> .")
    assert workflows == len(list(SEED_DIRECTORY.glob("items/workflows/*")))
    assert client.get(path).status_code == 401

    # The full variant (owner's question of 10 Dec 11:41; release artefacts base and full,
    # V14): the inferred triples are apart from the asserted ones, and full is both. Under
    # the process ontology, a Workflow is a P-Plan plan.
    asserted = set(first.text.splitlines())
    inferred = client.get(path, params={"variant": "inferred"}, headers=headers)
    full = client.get(path, params={"variant": "full"}, headers=headers)
    assert inferred.status_code == full.status_code == 200, inferred.text
    assert inferred.text
    assert not asserted & set(inferred.text.splitlines())
    assert full.text.splitlines() == sorted([*first.text.splitlines(), *inferred.text.splitlines()])
    workflow_subjects = {
        line.split(" ", 1)[0]
        for line in asserted
        if line.endswith(f"{RDF_TYPE} <{DMWP.term('Workflow').value}> .")
    }
    plans = {
        line.split(" ", 1)[0]
        for line in full.text.splitlines()
        if line.endswith(f"{RDF_TYPE} <{P_PLAN_PLAN}> .")
    }
    assert workflow_subjects <= plans
