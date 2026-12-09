"""A fictional export becomes a reviewed change set, never a direct main write."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.content.project.test_question_imports import FIXTURE
from tests.content.versioning.test_change_set_routes import (
    _assert_problem,
    _project_with_reader,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=CREATOR_CURATES_NOTHING,
    )
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def test_import_requires_permission_proposes_then_skips_pending_and_merged_ids(
    client: TestClient,
) -> None:
    project, admin, admin_id, reader = _project_with_reader(client)
    let_sole_curators_merge(client, admin, project, "data_model", "governance")
    route = f"/api/projects/{project}/content/competency-question-imports"
    body = {"csv": FIXTURE.read_text(encoding="utf-8"), "export_date": "2026-10-20"}
    assert client.post(route, headers=reader, json=body).status_code == 403
    proposal = client.post(route, headers=admin, json=body)
    assert proposal.status_code == 200, proposal.text
    view = proposal.json()
    assert view["change_set"]["state"] == "open"
    assert len(view["items"]) == 2
    listing = client.get(f"/api/projects/{project}/content/items", headers=admin).json()
    assert listing["total_item_count"] == 0
    assert client.post(route, headers=admin, json=body).json() is None
    curate_kind(client, admin, project, admin_id, "competency_question")
    change_set = f"/api/content/change-sets/{view['change_set']['change_set_id']}"
    merge = {"reviewed_head": view["head"], "reason": "Reviewed fictional questions."}
    _assert_problem(
        client.post(f"{change_set}/merge", headers=admin, json=merge),
        409,
        "review_acknowledgement_required",
    )
    review = client.get(f"{change_set}/review", headers=admin).json()
    unchecked = sorted(item["new"] for item in view["items"])
    assert sorted(review["open_findings"]["unchecked_question_ids"]) == unchecked
    merged = client.post(
        f"{change_set}/merge",
        headers=admin,
        json={
            **merge,
            "acknowledgement": {
                "check_run_id": review["review"]["checks"]["check_run_id"],
                "conflict_check_id": review["conflict_check"]["conflict_check_id"],
                "note": "Both imported questions have no query or expected result.",
            },
        },
    )
    assert merged.status_code == 200, merged.text
    recorded = merged.json()["decisions"][0]["acknowledgement"]["open_findings"]
    assert sorted(recorded["unchecked_question_ids"]) == unchecked
    # Import is one-time by original ID, even if a later snapshot edits the wording/date.
    body["export_date"] = "2026-10-21"
    body["csv"] = body["csv"].replace("Which dragons", "Which invented dragons")
    assert client.post(route, headers=admin, json=body).json() is None
    listing = client.get(f"/api/projects/{project}/content/items", headers=admin).json()
    assert listing["total_item_count"] == 2
    opened = client.get(f"/api/content/items/{listing['items'][0]['reference']}", headers=admin)
    assert (
        opened.json()["competency_question"]["provenance"]["original_id"]
        == "00000000-0000-4000-8000-000000000001"
    )


def test_bad_row_leaves_no_content_or_proposal(client: TestClient) -> None:
    project, admin, _, _ = _project_with_reader(client)
    response = client.post(
        f"/api/projects/{project}/content/competency-question-imports",
        headers=admin,
        json={"csv": "Question,ID\nValid,one\n,second\n", "export_date": "2026-10-20"},
    )
    assert response.status_code == 422, response.text
    assert client.get(f"/api/projects/{project}/content", headers=admin).status_code == 404
    assert client.get(f"/api/projects/{project}/content/change-sets", headers=admin).json() == []
