"""The shipped DMW library's two starts, run once per session (ADR-0037 D1): the first installs
it and replays its history, the second loads it again over that state. Each start is recorded.
The state the first start left is stored once a run (`tests/stored_state.py`): a test that
changes the library itself starts its own server on a copy (`shipped_library_installed`), on any
worker, instead of replaying the history again. The second server, on a copy too, stays live for
tests using separate projects (`shipped_library_world`); these join `SHIPPED_LIBRARY_GROUP`, so
under `--dist=loadgroup` one worker holds it. tests/conftest.py loads this as a plugin. All keep
`library_install`: xdist hands out a group where its first test sits, so the install starts in
the first wave beside the others (tests/conftest.py). MongoDB; the shipped library and a
fictional administrator."""

from __future__ import annotations

import contextlib
import json
import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.content.public.project import read_item_file
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import readable_json_bytes
from tests.api.library_extraction import LIBRARY
from tests.api.test_dmw_library import (
    _content_versions,
    _installing,
    _latest,
    _load_outcome,
    _log_in_headers,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader
from tests.seed.seed_files import item_file_codec
from tests.stored_state import StoredState, built_once
from tests.support import LIBRARY_INSTALL_MARKER, at, clear_dmw_environment, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.content.services.process.project_starts import ProjectStartService
    from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.refs import CollectionVersionRef

SHIPPED_LOAD_BOUND_SECONDS: Final = 1800.0
"""The shipped library replays every version it shipped at its first start: the slowest of its
tests, both starts with it, took 198 to 430 s in 62 passing lanes, and the first start alone
more than 600 s beside a second worker on phuoc-yu (dmw-gate-focused-779f6771-0e7ae7dd, 30
Nov), which a 600 s bound here cut while it still loaded. So a start ends by its own state
(installed, or failed with its reason), and this bound only stops a hang where nothing else
does: below the bound a `library_install` test gets (tests/time_limits.py, 3000 s), so a start
that hangs ends here, with its reason, before the hang guard's traceback."""
SHIPPED_LIBRARY_GROUP: Final = "shipped_library"
_PAGE: Final = 100
"""Items listed, and their versions labelled, per request."""
_INSTALL_FIXTURE: Final = "shipped_library_installed"
NEXT_RELEASE_RETIRED: Final = "workflows/improve-this-process.json"
"""A top-level Workflow nothing names, and the only one that pins `NEXT_RELEASE_CHANGED`."""
NEXT_RELEASE_CHANGED: Final = "steps/propose-the-process-change.json"


def mark_install_users(items: list[pytest.Item]) -> None:
    """Marks every test that uses this install `library_install`, whatever its module marks: the
    first of them pays the install in its setup, so each runs first and gets the install's bound
    (tests/time_limits.py). tests/conftest.py calls this before it orders the tests."""
    for item in items:
        uses_install = _INSTALL_FIXTURE in getattr(item, "fixturenames", ())
        if uses_install and item.get_closest_marker(LIBRARY_INSTALL_MARKER) is None:
            item.add_marker(LIBRARY_INSTALL_MARKER)


@dataclass(frozen=True, slots=True)
class LibraryStart:
    """What one start left of the library it published, read before its server stopped."""

    library: str
    started: CollectionVersionRef | None
    latest: str
    content_versions: list[str]
    items: dict[str, str]
    """Each item at the latest version, its reference by item ID."""
    item_versions: set[str]
    open_change_sets: list[str]
    merged_change_sets: list[str]
    process_ontology: UpgradeState | None


@dataclass(frozen=True, slots=True)
class ShippedLibraryStarts:
    first: LibraryStart
    second: LibraryStart


@dataclass(frozen=True, slots=True)
class ShippedLibraryInstalled:
    """The library just installed: its first start's server, stopped and stored."""

    state: StoredState
    start: LibraryStart
    reader_project: str
    reader: dict[str, str]


@dataclass(frozen=True, slots=True)
class ShippedLibraryWorld:
    """One installed library; consumers create separate projects and leave it unchanged."""

    client: TestClient
    reader_project: str
    reader: dict[str, str]
    starts: ShippedLibraryStarts


@pytest.fixture(scope="session")
def shipped_library_installed(
    tmp_path_factory: pytest.TempPathFactory,
) -> ShippedLibraryInstalled:
    return built_once(tmp_path_factory, "shipped-library-installed", _install)


def _install(directory: Path) -> ShippedLibraryInstalled:
    with _session_settings(directory) as settings:
        # Every recorded version's process graph too: test_shipped_library_versions.py reads them.
        with _installing(settings, directory, LIBRARY, check_every_version=True) as client:
            project, administrator, _, reader = _project_with_reader(client)
            start = _recorded(client, administrator)
        return ShippedLibraryInstalled(
            StoredState.read(settings, directory), start, project, reader
        )


@pytest.fixture(scope="session")
def shipped_library_world(
    tmp_path_factory: pytest.TempPathFactory, shipped_library_installed: ShippedLibraryInstalled
) -> Iterator[ShippedLibraryWorld]:
    directory = tmp_path_factory.mktemp("shipped-library")
    with _session_settings(directory) as settings:
        shipped_library_installed.state.copy_into(settings, directory)
        with _installing(settings, directory, LIBRARY) as client:
            second = _recorded(client, _log_in_headers(client))
            yield ShippedLibraryWorld(
                client,
                shipped_library_installed.reader_project,
                shipped_library_installed.reader,
                ShippedLibraryStarts(shipped_library_installed.start, second),
            )


@contextlib.contextmanager
def _session_settings(directory: Path) -> Iterator[DmwSettings]:
    """The settings of a session's own server, its database given back on exit."""
    with pytest.MonkeyPatch.context() as patch:
        # Session fixtures start before the autouse `isolated_environment`.
        clear_dmw_environment(patch)
        settings = mongo_test_settings(directory)
        try:
            yield settings
        finally:
            release_test_database(settings)


@pytest.fixture(scope="session")
def shipped_library_starts(shipped_library_world: ShippedLibraryWorld) -> ShippedLibraryStarts:
    return shipped_library_world.starts


def shipped_load_outcome(client: httpx2.Client, headers: dict[str, str]) -> dict[str, JsonValue]:
    """This start's load of the shipped library once it has ended by its own state, within
    SHIPPED_LOAD_BOUND_SECONDS."""
    return _load_outcome(client, headers, within=SHIPPED_LOAD_BOUND_SECONDS)


def started_at(client: TestClient, project_id: str) -> CollectionVersionRef | None:
    """The project's start, as its start owner records it."""
    assert client.portal is not None
    return client.portal.call(project_starts(client).started_at, ProjectId.parse(project_id))


def project_starts(client: TestClient) -> ProjectStartService:
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    return resources.content.project_starts


def _recorded(client: TestClient, headers: dict[str, str]) -> LibraryStart:
    outcome = shipped_load_outcome(client, headers)
    assert outcome["state"] == "installed", f"The DMW library failed: {outcome['reason']}"
    library = str(outcome["project_id"])
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    preflight = client.portal.call(
        resources.content.process_ontology.preflight, ProjectId.parse(library)
    )
    items = _items(client, headers, library)
    return LibraryStart(
        library=library,
        started=started_at(client, library),
        latest=_latest(client, headers, library),
        content_versions=_content_versions(client, headers, library),
        items=items,
        item_versions=_item_versions(client, headers, library, list(items.values())),
        open_change_sets=_change_sets(client, headers, library, "open"),
        merged_change_sets=_change_sets(client, headers, library, "merged"),
        process_ontology=None if preflight is None else preflight.state,
    )


def _items(client: httpx2.Client, headers: dict[str, str], project_id: str) -> dict[str, str]:
    """Each item's reference at the project's latest version, by item ID."""
    references: dict[str, str] = {}
    while True:
        listing = client.get(
            f"/api/projects/{project_id}/content/items",
            params={"offset": len(references), "limit": _PAGE},
            headers=headers,
        )
        assert listing.status_code == 200, listing.text
        page = [str(at(item, "reference")) for item in each(listing.json(), "items")]
        references.update((reference.split("@")[0], reference) for reference in page)
        if not page or len(references) >= int(str(at(listing.json(), "total_item_count"))):
            return references


def _item_versions(
    client: TestClient, headers: dict[str, str], project_id: str, references: list[str]
) -> set[str]:
    """The labels of these item versions."""
    versions: set[str] = set()
    for first in range(0, len(references), _PAGE):
        labelled = client.get(
            f"/api/projects/{project_id}/version-labels",
            params={"item_version": references[first : first + _PAGE]},
            headers=headers,
        )
        assert labelled.status_code == 200, labelled.text
        versions.update(str(at(entry, "label", "version")) for entry in labelled.json())
    return versions


def _change_sets(
    client: httpx2.Client, headers: dict[str, str], project_id: str, state: str
) -> list[str]:
    listed = client.get(
        f"/api/projects/{project_id}/content/change-sets",
        params={"state": state},
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    return [str(entry["change_set_id"]) for entry in listed.json()]


def next_release(directory: Path) -> tuple[Path, str, bytes]:
    """The shipped library's next release, a copy in `directory`: `NEXT_RELEASE_RETIRED`
    retired, `NEXT_RELEASE_CHANGED` changed, so a start on it moves the library to another
    version. Its folder, the retired root's item ID and the changed part's new file."""
    seed = directory / "next-library"
    shutil.copytree(LIBRARY, seed)
    root = seed / "items" / NEXT_RELEASE_RETIRED
    root_id = str(json.loads(root.read_bytes())["item_id"])
    root.unlink()
    part = seed / "items" / NEXT_RELEASE_CHANGED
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
