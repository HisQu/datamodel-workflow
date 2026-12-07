"""A reader downloads one reviewed Workflow version as a draft Workflow RO-Crate (GW-11): a
valid Workflow RO-Crate 1.1 whose main entity is that version, with the step it runs and
its typed input. Fictional projects and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_process_contract_routes import _human_step, _workflow
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.ontology_releases.test_workflow_crate import (
    assert_valid_workflow_crate,
    linked,
)
from tests.content.versioning.test_change_set_routes import _project_with_reader
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_a_reader_downloads_a_workflow_version_as_a_valid_crate(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(application.create_app(settings)) as client:
            project_id, administrator, administrator_id, reader = _project_with_reader(client)
            made = _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [_human_step("Check our draft", ["text"])],
            )
            (step,) = [str(at(item, "new")) for item in each(made, "items")]
            merged = _merged(
                client,
                administrator,
                project_id,
                administrator_id,
                [{"operation": "create", "content": _workflow(step, "A fictional check.")}],
            )
            (workflow,) = [str(at(item, "new")) for item in each(merged, "items")]

            crate = client.get(
                f"/api/projects/{project_id}/content/workflows/{workflow}/ro-crate", headers=reader
            )
            unknown = client.get(
                f"/api/projects/{project_id}/content/workflows/{step}/ro-crate", headers=reader
            )

            assert crate.status_code == 200, crate.text
            assert crate.headers["content-type"] == "application/zip"
            entities = assert_valid_workflow_crate(crate.content, tmp_path / "crate")
            main = linked(entities, entities["./"], "mainEntity")
            assert at(main, "identifier") == workflow
            assert len(each(main, "step")) == 1
            check = linked(entities, main, "step", 0)
            assert at(linked(entities, check, "workExample"), "identifier") == step
            draft = linked(entities, main, "input", 0)
            assert (at(draft, "name"), at(draft, "valueRequired")) == ("draft", True)
            assert unknown.status_code == 404, unknown.text
    finally:
        release_test_database(settings)
