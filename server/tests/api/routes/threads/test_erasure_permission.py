"""Spec (F158 part 3's owner, 4 Nov 00:13, item 4, and 00:15, R1; Johannes, 3 Nov 23:45: a
project's administrator removes a Run in the app): the Run's viewer actions say whether the
viewer may remove it, by the erasure route's own guard. The project's administrator is offered
Remove; a member who may not delete the project is refused it, and the route refuses them.
Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.browser_tab import tab_headers
from tests.api.routes.threads.test_live_revocation import _member_session
from tests.api.threads_setup import SERVER_ORIGIN, ApiWorld, _ok, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=f"""
        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
    """,
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _remove(overview: object) -> object:
    [remove] = [
        action for action in each(overview, "viewer", "actions") if at(action, "action") == "remove"
    ]
    return remove


def test_only_who_may_delete_the_project_is_offered_remove_and_admitted(world: ApiWorld) -> None:
    run = world.thread_id
    administrator = _ok(world.client.get(f"/api/threads/{run}", headers=world.headers))
    assert at(_remove(administrator), "allowed") is True
    cookie, _user_id, csrf, tag = _member_session(world)

    seen = world.client.get(f"/api/threads/{run}", headers={"cookie": cookie, **tab_headers(tag)})
    refused = world.client.post(
        f"/api/projects/{world.project_id}/threads/erasures",
        headers={"cookie": cookie, **tab_headers(tag, csrf_token=csrf)},
        json={"thread_ids": [run], "dry_run": True},
    )

    assert seen.status_code == 200, seen.text
    assert at(_remove(seen.json()), "refusal") == "missing_permission"
    assert (refused.status_code, refused.json()["code"]) == (403, "permission_denied"), refused.text
