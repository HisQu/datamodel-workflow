"""The visible-text checks' fictional world (tests/e2e/visible_text_world.py): its project's data
model is the one its accepted instance data was extracted with. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.threads_setup import _ok
from tests.content.mongo_support import release_test_database
from tests.e2e.visible_text_world import MODEL, _stage, world_settings
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def _history(client: TestClient, world: ApiWorld) -> str:
    """The project's model versions and its change sets, for a failure to name."""
    project = f"/api/projects/{world.project_id}/content"
    versions = _ok(client.get(f"{project}/versions", headers=world.headers))
    change_sets = _ok(client.get(f"{project}/change-sets", headers=world.headers))
    return "\n".join(
        [
            "versions, newest first:",
            *(f"  {at(version, 'message')!r}" for version in each(versions)),
            "change sets:",
            *(f"  {at(item, 'state')} {at(item, 'title')!r}" for item in each(change_sets)),
        ]
    )


def test_the_newest_model_version_holds_the_module_the_accepted_data_uses(tmp_path: Path) -> None:
    """The world's statements are accepted instance data typed by its ontology module (`MODEL`),
    so the module is in the project's newest model version: what the Data model page shows by
    default (FR-MODEL-1), not only in the version the extraction ran at."""
    settings = world_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as client:
            world, _ = _stage(client)
            listing = _ok(
                client.get(
                    f"/api/projects/{world.project_id}/content/ontology/terms",
                    headers=world.headers,
                )
            )
            names = [at(module, "name") for module in each(listing, "modules")]
            assert MODEL[0].name in names, f"modules {names}\n{_history(client, world)}"
    finally:
        release_test_database(settings)
