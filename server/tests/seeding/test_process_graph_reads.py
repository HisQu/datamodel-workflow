"""The process graph through the API (process-governance.md PG-2), on the seeded example
project over MongoDB: the same bytes on every read, every seed Workflow in it, and
`read_project` required. Fictional seed and people only."""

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
