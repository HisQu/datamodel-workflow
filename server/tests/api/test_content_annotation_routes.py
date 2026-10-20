"""Content annotations into a change set over HTTP (Q-43): a fake connector annotates the
invented entry with a step whose output goes to `content_change_set`, and the change set
and its artifact are named after the document's key, not its ID. Fictional texts only."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.test_knowledge_data_routes import _annotated
from tests.api.threads_setup import SERVER_ORIGIN, ApiWorld, build_api_world
from tests.content.mongo_support import (
    THREADS_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=THREADS_TEST_DATABASE_PREFIX,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client, annotation_destination="content_change_set")
    finally:
        drop_test_database(settings)


def test_an_annotation_change_set_names_the_document_by_its_key(api_world: ApiWorld) -> None:
    world = api_world
    _annotated(world)

    listed = world.client.get(
        f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers
    )
    assert listed.status_code == 200, listed.text
    title = "Annotations of 1/1, from step annotate"
    proposed = [change_set for change_set in listed.json() if at(change_set, "title") == title]
    assert len(proposed) == 1, [at(change_set, "title") for change_set in listed.json()]
    view = world.client.get(
        f"/api/content/change-sets/{at(proposed[0], 'change_set_id')}", headers=world.headers
    )
    assert view.status_code == 200, view.text
    assert '"Annotations of 1/1"' in json.dumps(view.json(), ensure_ascii=False)
