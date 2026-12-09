"""A new project's content before its first change set (app audit, ux-app-setup F02): it
lists no model versions instead of failing, and opening it gives the first, empty version
a free Thread binds. Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.content.versioning.test_change_set_routes import (
    _assert_problem,
    _project_with_reader,
    _proposal,
)
from tests.content.versioning.test_change_set_routes import client as client  # noqa: PLC0414 - pytest fixture

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

pytestmark = pytest.mark.mongo_integration


def test_an_exact_model_version_resolves_outside_the_newest_page(client: TestClient) -> None:
    """F77: names of old release inputs need exact metadata, independent of page size."""
    project, administrator, actor, reader = _project_with_reader(client)
    let_sole_curators_merge(client, administrator, project, "data_model", "governance")
    content = f"/api/projects/{project}/content"
    old = client.post(content, headers=administrator).json()["latest_version"]
    proposed = client.post(f"{content}/change-sets", headers=administrator, json=_proposal()).json()
    for kind in ("ontology_module", "shapes", "competency_question"):
        curate_kind(client, administrator, project, actor, kind)
    review = client.get(
        f"/api/content/change-sets/{proposed['change_set']['change_set_id']}/review",
        headers=administrator,
    ).json()
    merged = client.post(
        f"/api/content/change-sets/{proposed['change_set']['change_set_id']}/merge",
        headers=administrator,
        json={
            "reviewed_head": proposed["head"],
            "reason": "Fictional model",
            "acknowledgement": {
                "check_run_id": review["review"]["checks"]["check_run_id"],
                "conflict_check_id": review["conflict_check"]["conflict_check_id"],
                "note": "The fixture question has no expected answer.",
            },
        },
    )
    assert merged.status_code == 200, merged.text
    newest = client.get(f"{content}/versions", headers=reader, params={"limit": 1}).json()
    assert newest[0]["reference"] != old
    exact = client.get(
        f"{content}/versions", headers=reader, params={"limit": 1, "version": old.split("@")[1]}
    )
    assert exact.status_code == 200, exact.text
    assert [entry["reference"] for entry in exact.json()] == [old]
    assert exact.json()[0]["committed_at"]


def test_a_new_project_lists_no_versions_and_opens_its_content_for_a_free_thread(
    client: TestClient,
) -> None:
    project_id, administrator, _, reader = _project_with_reader(client)
    content = f"/api/projects/{project_id}/content"

    listed = client.get(f"{content}/versions", headers=reader)
    assert (listed.status_code, listed.json()) == (200, [])
    _assert_problem(client.post(content, headers=reader), 403, "permission_denied")

    opened = client.post(content, headers=administrator)
    assert opened.status_code == 200, opened.text
    latest = opened.json()["latest_version"]
    again = client.post(content, headers=administrator)
    assert again.json()["latest_version"] == latest
    versions = client.get(f"{content}/versions", headers=reader).json()
    assert [version["reference"] for version in versions] == [latest]

    thread = client.post(
        f"/api/projects/{project_id}/threads",
        headers=administrator,
        json={
            "title": "Free conversation",
            "workflow": None,
            "bindings": {"content_version": latest, "corpus_version": None, "subject": None},
            "settings": None,
            "client_request_id": "fictional-free-thread-1",
        },
    )
    assert thread.status_code == 201, thread.text
