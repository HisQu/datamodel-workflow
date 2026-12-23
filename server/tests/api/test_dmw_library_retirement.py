"""Spec (the orchestrator, 3 Nov 21:34, on the Workflows lead's witness): a load retires the
items its seed no longer ships in the same change set as its `items/` layer, so the layer's
checks see the head the load leaves. A retired top-level Workflow that still pins the earlier
version of a part `items/` changes would otherwise stay in the head those checks read, with no
step facts for that version, and the library's own process shapes refuse the layer (PS-2:
"exports nothing and none of its steps proposes anything"): "The DMW library could not be
installed", as on wt/library-sweep 789578785 and as a live upgrade would.

The shipped library as its session install left it (`shipped_library_world`'s stored first
start), then a start on its next release, copied with improve-this-process retired and the step
only it pins (propose-the-process-change) changed. MongoDB; a fictional administrator.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import read_item_file
from dmw.seeding.loader_change_sets import LOADER_TITLE_PREFIX
from dmw.seeding.process_seed import git_blob_id
from tests.api.shipped_library import (
    SHIPPED_LIBRARY_GROUP,
    ShippedLibraryWorld,
    next_release,
    shipped_load_outcome,
)
from tests.api.test_dmw_library import _installing, _log_in_headers
from tests.content.mongo_support import mongo_test_settings, release_test_database

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

pytestmark = [pytest.mark.mongo_integration, pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)]


def _layer_process_checks(
    client: TestClient, headers: dict[str, str], library: str
) -> list[JsonValue]:
    """The process checks of the latest `items/` layer change set the loader merged."""
    merged = client.get(
        f"/api/projects/{library}/content/change-sets",
        params={"state": "merged"},
        headers=headers,
    )
    assert merged.status_code == 200, merged.text
    layer = next(
        entry
        for entry in merged.json()
        if str(entry["title"]).startswith(LOADER_TITLE_PREFIX)
        and str(entry["title"]).endswith(": items")
    )
    view = client.get(f"/api/content/change-sets/{layer['change_set_id']}", headers=headers)
    assert view.status_code == 200, view.text
    process = view.json()["checks"]["process"]
    assert process is not None, layer["title"]
    return list(process["results"])


def test_the_library_installs_a_release_that_retires_a_root_whose_part_it_changes(
    tmp_path: Path, shipped_library_world: ShippedLibraryWorld
) -> None:
    library = shipped_library_world.starts.first.library
    settings = mongo_test_settings(tmp_path)
    try:
        shipped_library_world.installed.copy_into(settings, tmp_path)
        seed, root_id, part_file = next_release(tmp_path)
        part_id = str(read_item_file(part_file).item_id)

        with _installing(settings, tmp_path, seed) as client:
            administrator = _log_in_headers(client)
            second = shipped_load_outcome(client, administrator)

            assert second == {"project_id": library, "state": "installed", "reason": None}
            items = f"/api/projects/{library}/content/items/by-id"
            gone = client.get(f"{items}/{root_id}", headers=administrator)
            assert gone.status_code == 404, gone.text
            part = client.get(f"{items}/{part_id}", headers=administrator)
            assert part.status_code == 200, part.text
            assert part.json()["reference"] == f"{part_id}@{git_blob_id(part_file)}"
            # The `items/` layer is no replay of history: its process checks ran.
            assert _layer_process_checks(client, administrator, library)
    finally:
        release_test_database(settings)
