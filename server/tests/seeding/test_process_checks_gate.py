"""The process checks as the semantic gate, end to end over MongoDB (process-governance.md
PG-3, PG-5, ADR-0021): a project pinning the DMW library checks every change set that touches
a process item on its process graph with the library's process shapes and questions, in the
same check run, and a violation is an open finding the merging curator acknowledges. The
library is installed as every start installs it, into the installation's own project
(ADR-0037). Fictional items only."""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.seeding import DmwApiClient
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

LIBRARY_SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "library"
LIBRARY_INSTALLED_WITHIN_SECONDS: Final = 300.0
"""The shipped library replays its history at the first start."""
PINNED_WITHIN_SECONDS: Final = 60.0
SHAPES_ITEM_ID: Final = "01a158ff-b22c-7065-9593-fedc1bdcf4b9"
UNDESCRIBED_PROMPT: Final[dict[str, JsonValue]] = {
    "kind": "prompt",
    "name": "Fictional prompt without a description",
    "text": "Read {document}.\n",
}


@pytest.mark.mongo_integration
@pytest.mark.library_seed
def test_a_process_violation_is_an_open_finding_in_the_same_check_run(tmp_path: Path) -> None:
    with running_application(tmp_path, dmw_library=LIBRARY_SEED) as client:
        api = DmwApiClient(TestClientTransport(client))
        api.log_in(CURATOR_EMAIL, PASSWORD)
        api.wait_for_dmw_library(seconds=LIBRARY_INSTALLED_WITHIN_SECONDS)
        session = client.post(
            "/api/accounts/sessions",
            json={"email": CURATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
        ).json()
        headers = {"Authorization": f"Bearer {session['session_token']}"}
        created = client.post("/api/projects", json={"name": "Fictional project"}, headers=headers)
        assert created.status_code == 201, created.text
        project_id = str(created.json()["id"])
        _wait_until_pinned(client, headers, project_id)
        proposed = api.propose_change_set(
            project_id,
            "Add a prompt without a description",
            [{"operation": "create", "content": UNDESCRIBED_PROMPT}],
        )
        change_set_id = proposed.change_set.change_set_id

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
    # The library's process shapes check the project's change set (PG-5).
    (shapes,) = [r for r in process["results"] if r["check_id"].startswith(SHAPES_ITEM_ID)]
    assert any(
        finding["message"].startswith("PS-1:") and finding["severity"] == "violation"
        for finding in shapes["findings"]
    )
    assert shapes["check_id"] in review.open_findings.failing_check_ids
    assert review.open_findings.needs_acknowledgement


def _wait_until_pinned(client: TestClient, headers: dict[str, str], project_id: str) -> None:
    """Return once the new project holds its bindings, which pin the DMW library
    (ADR-0037 D2)."""
    deadline = time.monotonic() + PINNED_WITHIN_SECONDS
    while True:
        listing = client.get(f"/api/projects/{project_id}/content/items", headers=headers)
        if listing.status_code == 200 and any(
            item["name"] == "Project bindings" for item in listing.json()["items"]
        ):
            return
        assert time.monotonic() < deadline, "The project did not pin the DMW library in time."
        time.sleep(0.2)
