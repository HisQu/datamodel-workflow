"""Spec: D6 fold's route, `POST /content/change-sets/{id}/folds`, acts through the Thread
step that decides the change set (ADR-0026-D6). A fold that names no other question is
`invalid_value` on `fold`; one on a change set no review step waits on is
`illegal_state_transition`, and nothing changes. Fictional questions only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.api.project_groups import curate_kind
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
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
    settings = mongo_test_settings(tmp_path, extra_configuration=CREATOR_CURATES_NOTHING)
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def _question(words: str) -> dict[str, object]:
    return {
        "operation": "create",
        "content": {
            "kind": "competency_question",
            "question": words,
            "sparql": None,
            "example_answer": None,
            "expected_result": None,
            "tags": [],
        },
    }


def test_a_fold_route_refuses_a_bad_fold_and_a_change_set_without_a_waiting_review(
    client: TestClient,
) -> None:
    project, admin, admin_id, _ = _project_with_reader(client)
    curate_kind(client, admin, project, admin_id, "competency_question")
    proposed = client.post(
        f"/api/projects/{project}/content/change-sets",
        headers=admin,
        json={
            "title": "Fictional questions",
            "edits": [
                _question("Which fictional monks lived in Cloudvale?"),
                _question("Who were the fictional monks of Cloudvale?"),
            ],
        },
    )
    assert proposed.status_code == 201, proposed.text
    view = proposed.json()
    kept, folded = (item["item_id"] for item in view["items"])
    route = f"/api/content/change-sets/{view['change_set']['change_set_id']}/folds"
    fold = {
        "reviewed_head": view["head"],
        "keep": kept,
        "fold": [folded],
        "question": None,
        "comment": None,
        "client_key": "fold-route",
    }

    nothing_folded = client.post(route, headers=admin, json={**fold, "fold": [kept]})
    _assert_problem(nothing_folded, 422, "invalid_value")
    assert nothing_folded.json()["details"]["field"] == "fold"
    _assert_problem(client.post(route, headers=admin, json=fold), 409, "illegal_state_transition")
    after = client.get(
        f"/api/content/change-sets/{view['change_set']['change_set_id']}", headers=admin
    )
    assert after.json()["head"] == view["head"]
