"""Spec (the orchestrator, 3 Nov 21:34, on the Workflows lead's witness): a load retires the
items its seed no longer ships in the same change set as its `items/` layer, so the layer's
checks see the head the load leaves. A retired top-level Workflow that still pins the earlier
version of a part `items/` changes would otherwise stay in the head those checks read, with no
step facts for that version, and the library's own process shapes refuse the layer (PS-2:
"exports nothing and none of its steps proposes anything"): "The DMW library could not be
installed", as on wt/library-sweep 789578785 and as a live upgrade would.

Two starts on one database: the shipped library, then its next release, copied with
improve-this-process retired and the step only it pins (propose-the-process-change) changed.
MongoDB; a fictional administrator.
"""

from __future__ import annotations

import json
import shutil
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import read_item_file
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding.process_seed import git_blob_id
from tests.api.library_extraction import LIBRARY
from tests.api.shipped_library import SHIPPED_INSTALLED_WITHIN_SECONDS
from tests.api.test_dmw_library import _dmw_project, _installing, _log_in_headers, _wait_for
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

ROOT: Final = "workflows/improve-this-process.json"
"""A top-level Workflow nothing names, and the only one that pins `PART`."""
PART: Final = "steps/propose-the-process-change.json"


def _next_release(directory: Path) -> tuple[Path, str, bytes]:
    """The shipped library's next release: `ROOT` retired, `PART` changed. Its folder, the
    root's item ID and the part's new file."""
    seed = directory / "next-library"
    shutil.copytree(LIBRARY, seed)
    root = seed / "items" / ROOT
    root_id = str(json.loads(root.read_bytes())["item_id"])
    root.unlink()
    part = seed / "items" / PART
    stored = read_item_file(part.read_bytes())
    definition = stored.content.definition.model_copy(  # type: ignore[union-attr]
        update={"description": "Propose the change, in a fictional next version."}
    )
    changed = item_file_codec().serialise(
        stored.item_id, stored.content.model_copy(update={"definition": definition})
    )
    part.write_bytes(changed)
    manifest = seed / "seed.json"
    declared = json.loads(manifest.read_bytes())
    declared["retired"] = [*declared["retired"], {"item_id": root_id, "kind": "workflow"}]
    manifest.write_bytes(readable_json_bytes(declared))
    return seed, root_id, changed


def _settled(client: TestClient, headers: dict[str, str]) -> JsonValue | None:
    """The installation's load once it ended, installed or failed."""
    read = client.get("/api/dmw-library", headers=headers).json()
    return read if read["state"] != "loading" else None


def test_the_library_installs_a_release_that_retires_a_root_whose_part_it_changes(
    tmp_path: Path,
) -> None:
    settings = mongo_test_settings(tmp_path)
    within = SHIPPED_INSTALLED_WITHIN_SECONDS
    try:
        with _installing(settings, tmp_path, LIBRARY) as client:
            _project_with_reader(client)
            administrator = _log_in_headers(client)
            first = _wait_for(partial(_settled, client, administrator), within=within)
            assert first["state"] == "installed", first  # type: ignore[index]
            library = _wait_for(partial(_dmw_project, client, administrator))
        next_release, root_id, part_file = _next_release(tmp_path)
        part_id = str(read_item_file(part_file).item_id)

        with _installing(settings, tmp_path, next_release) as client:
            administrator = _log_in_headers(client)
            second = _wait_for(partial(_settled, client, administrator), within=within)

            assert second == {"project_id": library["id"], "state": "installed", "reason": None}
            items = f"/api/projects/{library['id']}/content/items/by-id"
            gone = client.get(f"{items}/{root_id}", headers=administrator)
            assert gone.status_code == 404, gone.text
            part = client.get(f"{items}/{part_id}", headers=administrator)
            assert part.status_code == 200, part.text
            assert part.json()["reference"] == f"{part_id}@{git_blob_id(part_file)}"
    finally:
        release_test_database(settings)
