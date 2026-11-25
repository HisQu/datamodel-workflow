"""A tool written by hand as its file (IM-WORKFLOW-LISTS, permission audit E3): a new tool
starts from a file that is already a valid tool, and the file's text reads back into the
content a change set saves, or into the reasons it is no tool yet. Fictional project only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from tests.api.routes.process_authoring.test_process_authoring_routes import _project
from tests.api.routes.process_authoring.test_process_authoring_routes import client as client  # noqa: PLC0414 - pytest fixture

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

pytestmark = pytest.mark.mongo_integration

NEW_TOOL: Final = "01a2107a-0000-7000-8000-000000000001"


def test_a_new_tools_starter_file_reads_back_into_a_valid_tool(client: TestClient) -> None:
    project, headers = _project(client)
    starter = client.get(
        f"/api/projects/{project}/content/tool-files/starter",
        params={"item_id": NEW_TOOL},
        headers=headers,
    )
    assert starter.status_code == 200, starter.text
    text = starter.json()["text"]
    assert f'item_id = "{NEW_TOOL}"' in text

    read = client.post(
        f"/api/projects/{project}/content/tool-files/read", json={"text": text}, headers=headers
    )
    assert read.status_code == 200, read.text
    reading = read.json()
    assert reading["problems"] == []
    assert reading["content"]["kind"] == "tool"

    validated = client.post(
        f"/api/projects/{project}/content/definitions/validate",
        json={"content": reading["content"], "item_id": NEW_TOOL},
        headers=headers,
    )
    assert validated.status_code == 200, validated.text
    assert validated.json()["problems"] == []


def test_a_file_that_is_no_tool_says_why_instead_of_failing(client: TestClient) -> None:
    project, headers = _project(client)
    broken = '# /// dmw-tool\n# format = "dmw-tool/1"\n# name = "half_written"\n# ///\n'

    read = client.post(
        f"/api/projects/{project}/content/tool-files/read", json={"text": broken}, headers=headers
    )

    assert read.status_code == 200, read.text
    reading = read.json()
    assert reading["content"] is None
    assert "The header's item_id is not an item ID." in reading["problems"]
    assert any(problem.startswith("outputs") for problem in reading["problems"])


def test_reading_a_tool_file_needs_read_access_to_the_project(client: TestClient) -> None:
    project, _ = _project(client)

    read = client.post(f"/api/projects/{project}/content/tool-files/read", json={"text": ""})

    assert read.status_code == 401, read.text
