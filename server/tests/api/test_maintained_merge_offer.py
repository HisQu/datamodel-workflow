"""Spec: #336 and ADR-0044: while only an item the change keeps up to date blocks the merge, the
review does not offer Merge, and the block names its way on. Real path: the review route over
MongoDB; the world is built through the app's own content module, as the staged walk of "Keep it
up to date" builds it. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.resources import ApplicationResources
from dmw.content.public.project import ReplaceItem
from dmw.kernel.ids import ProjectId
from tests.api.routes.data.knowledge_world import ok
from tests.api.threads_setup import SERVER_ORIGIN, build_api_world
from tests.content.fictional_definitions import LABELS
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.process.maintained_support import fictional_world
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.content import ContentModule
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


async def _changed_labels(content: ContentModule, project: ProjectId) -> str:
    """The guideline is kept up to date from the label list; the change edits the list."""
    world = await fictional_world(content, project=project)
    changed = LABELS.model_copy(update={"description": "Changed."})
    view = await world.propose([ReplaceItem(world.items["label list"], changed)])
    return str(view.record.change_set_id)


def test_merge_is_not_offered_while_only_a_kept_up_to_date_item_blocks(
    api_world: ApiWorld,
) -> None:
    client, headers = api_world.client, api_world.headers
    project = ok(client.post("/api/projects", json={"name": "Fictional"}, headers=headers), 201)
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    change_set = client.portal.call(
        _changed_labels, resources.content, ProjectId.parse(str(project["id"]))
    )

    review = ok(client.get(f"/api/content/change-sets/{change_set}/review", headers=headers))

    assert [at(item, "fix") for item in each(review, "merge_blocks", "maintained_items")] == [
        "rebuild"
    ]
    assert at(review, "merge_blocks", "remedies") == {"maintained_items": ["request_changes"]}
    [merge] = [action for action in each(review, "actions") if at(action, "action") == "merge"]
    assert at(merge, "refusal") == "merge_blocked"
