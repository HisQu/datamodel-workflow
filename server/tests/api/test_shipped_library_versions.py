"""Spec: a project runs the library versions the library's tests run (G1 of the library proof,
2 Nov 2026). The DMW library as the server's launchers install it (`build_application` with
`seed/library`: its history replayed, then `items/`, then what `seed.json` retires) holds
exactly the items `current_library()` seeds for the end-to-end runs of every library Workflow
(tests/e2e/library_project.py). A process definition is at the version its file is, which the
pins of the other definitions name; any other item holds the file's content, since it is stored
in canonical form, as the loader itself compares them (`item_replacement.replaces`). Both
starts. MongoDB; the shipped library and a fictional administrator."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import read_item_file
from dmw.seeding.item_replacement import written_reference
from tests.api.library_extraction import current_library
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP
from tests.api.test_dmw_library import _log_in_headers

if TYPE_CHECKING:
    from tests.api.shipped_library import LibraryStart, ShippedLibraryWorld

pytestmark = pytest.mark.mongo_integration


@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_the_installed_library_holds_the_versions_the_library_tests_seed(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    world = shipped_library_world
    seeded = {str(item.file.item_id): item for item in current_library().items}
    headers = _log_in_headers(world.client)

    def differing(start: LibraryStart) -> list[str]:
        differences: list[str] = []
        for item_id, item in seeded.items():
            reference = start.items.get(item_id)
            if reference is None:
                differences.append(f"{item.path.name}: not installed")
            elif item.stored_as_written:
                if reference != written_reference(item):
                    differences.append(f"{item.path.name}: installed at {reference}")
            else:
                read = world.client.get(f"/api/content/items/{reference}/file", headers=headers)
                assert read.status_code == 200, read.text
                if read_item_file(read.content).content != item.file.content:
                    differences.append(f"{item.path.name}: installed {reference} differs")
        return differences

    for start in (world.starts.first, world.starts.second):
        assert set(start.items) - set(seeded) == set(), "installed beyond the seeded items"
        assert differing(start) == []
