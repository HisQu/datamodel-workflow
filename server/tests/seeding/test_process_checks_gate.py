"""The process checks as the semantic gate, end to end over MongoDB (process-governance.md
PG-3, ADR-0021): a project holding the library's process shapes and questions checks every
change set that touches a process item on its process graph, in the same check run, and a
violation is an open finding the merging curator acknowledges. Fictional items only."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

LIBRARY_SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "library"
SHAPES_ITEM_ID: Final = "01a158ff-b22c-7065-9593-fedc1bdcf4b9"
UNDESCRIBED_PROMPT: Final[dict[str, JsonValue]] = {
    "kind": "prompt",
    "name": "Fictional prompt without a description",
    "text": "Read {document}.\n",
}


@pytest.mark.mongo_integration
@pytest.mark.library_seed
def test_a_process_violation_is_an_open_finding_in_the_same_check_run(
    client: TestClient,
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seeded = seed_processes(
        api, read_process_seed(LIBRARY_SEED), project_name="Fictional library", user=user
    )
    # Every library item comes from its history; the items layer only fills what is missing.
    assert seeded.project_created
    assert sum(history.change_sets_replayed for history in seeded.history) > 0
    proposed = api.propose_change_set(
        seeded.project_id,
        "Add a prompt without a description",
        [{"operation": "create", "content": UNDESCRIBED_PROMPT}],
    )
    change_set_id = proposed.change_set.change_set_id
    session = client.post(
        "/api/accounts/sessions",
        json={"email": CURATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    ).json()
    headers = {"Authorization": f"Bearer {session['session_token']}"}

    view = client.get(f"/api/content/change-sets/{change_set_id}", headers=headers).json()
    review = api.review(change_set_id)

    checks = view["checks"]
    assert checks["status"] == "fail"
    assert all(result["status"] != "fail" for result in checks["results"])
    process = checks["process"]
    assert process["status"] == "fail"
    # Reasoning comes first in both reports (F72), each under IDs of its own.
    model_ids = {result["check_id"] for result in checks["results"]}
    process_ids = [result["check_id"] for result in process["results"]]
    assert process_ids[:2] == ["process:consistency", "process:unsatisfiable_classes"]
    assert model_ids.isdisjoint(process_ids)
    (shapes,) = [r for r in process["results"] if r["check_id"].startswith(SHAPES_ITEM_ID)]
    assert any(
        finding["message"].startswith("PS-1:") and finding["severity"] == "violation"
        for finding in shapes["findings"]
    )
    assert shapes["check_id"] in review.open_findings.failing_check_ids
    assert review.open_findings.needs_acknowledgement
