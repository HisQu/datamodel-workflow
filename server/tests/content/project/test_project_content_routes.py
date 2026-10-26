"""A new project's content before its first change set (app audit, ux-app-setup F02): it
lists no model versions instead of failing, and opening it gives the first, empty version
a free Thread binds. Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader
from tests.content.versioning.test_change_set_routes import client as client  # noqa: PLC0414 - pytest fixture

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

pytestmark = pytest.mark.mongo_integration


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
