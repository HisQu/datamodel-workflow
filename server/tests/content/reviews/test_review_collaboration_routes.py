"""The routes of working together in review over MongoDB (curation-ui.md CU-9, CU-10): a
member is asked to look and sees it in their inbox, presence names who is here, and bulk
marks need curation of every unit. Fictional people and ontologies only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.content.conflicts.test_conflict_check import CORE
from tests.content.mongo_support import (
    M5_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.content.versioning.test_change_set_routes import (
    _assert_problem,
    _assign_curator,
    _project_with_reader,
)
from tests.fictional_ontologies import PREFIXES

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=M5_TEST_DATABASE_PREFIX,
        extra_configuration=CREATOR_CURATES_NOTHING,
    )
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        drop_test_database(settings)


def test_a_member_is_asked_to_look_and_finds_it_in_their_inbox(client: TestClient) -> None:
    project_id, administrator, administrator_id, reader = _project_with_reader(client)
    _assign_curator(client, administrator, project_id, administrator_id, "ontology_module")
    proposed = client.post(
        f"/api/projects/{project_id}/content/change-sets",
        headers=administrator,
        json={
            "title": "Fictional core",
            "edits": [
                {
                    "operation": "create",
                    "content": {
                        "kind": "ontology_module",
                        "name": "Fictional core",
                        "turtle": CORE + PREFIXES + "ex:Priory a owl:Class .\n",
                    },
                }
            ],
        },
    ).json()
    change_set = f"/api/content/change-sets/{proposed['change_set']['change_set_id']}"
    members = client.get(f"/api/projects/{project_id}/members", headers=administrator).json()
    reader_id = next(m["user"]["id"] for m in members if m["user"]["id"] != administrator_id)

    _assert_problem(
        client.post(
            f"{change_set}/review-requests",
            headers=administrator,
            json={"asked": "0192f5a0-0000-7000-8000-000000000000", "note": "Look"},
        ),
        422,
        "invalid_value",
    )
    asked = client.post(
        f"{change_set}/review-requests",
        headers=administrator,
        json={"asked": reader_id, "unit_keys": ["conversation"], "note": "Please read."},
    )
    assert asked.status_code == 201, asked.text

    inbox = client.get(f"/api/projects/{project_id}/reviews/inbox", headers=reader).json()
    assert [entry["requests"][0]["note"] for entry in inbox["waiting_for_me"]] == ["Please read."]
    assert inbox["waiting_for_me"][0]["to_approve"] is False

    client.put(f"{change_set}/presence", headers=administrator, json={"unit_key": "conversation"})
    here = client.put(f"{change_set}/presence", headers=reader, json={"unit_key": None})
    assert here.status_code == 200, here.text
    assert here.json()["head"] == proposed["head"]
    assert {p["user_id"] for p in here.json()["present"]} == {administrator_id, reader_id}

    units = client.get(f"{change_set}/units", headers=reader).json()["units"]
    term_keys = [unit["key"] for unit in units if unit["kind"] == "term"]
    _assert_problem(
        client.post(
            f"{change_set}/marks/bulk-ok",
            headers=reader,
            json={"head": proposed["head"], "unit_keys": term_keys},
        ),
        403,
        "permission_denied",
    )
    marked = client.post(
        f"{change_set}/marks/bulk-ok",
        headers=administrator,
        json={"head": proposed["head"], "unit_keys": term_keys},
    )
    assert marked.status_code == 200, marked.text
    assert {mark["unit_key"] for mark in marked.json()["marks"]} == set(term_keys)
