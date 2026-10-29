"""Spec: the DMW library starts once, at the end of its first load, so every new server reads
it at 1.0.0, as a whole and each item, whatever history that load replayed (ADR-0033 D2;
F29: "initial version on first project start at 1.0.0 for all things"; MA-C7, Johannes 28
Oct: "yes make it 1.0.0"). A later start keeps that start, and a project that pinned the
library on a server that recorded none keeps its pin. MongoDB; fictional people."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.content.versioning.ports import ReferenceUpdate
from dmw.content.versioning.repository_layout import PROJECT_START_REFERENCE
from dmw.kernel.ids import ProjectId
from tests.api.test_dmw_library import (
    _content_versions,
    _dmw_project,
    _installing,
    _latest,
    _log_in_headers,
    _open_offers,
    _pins,
    _reconcile,
    _wait_for,
)
from tests.api.test_dmw_library_restart import _published_library
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.content.services.process.project_starts import ProjectStartService
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = pytest.mark.mongo_integration

_SHIPPED_LIBRARY: Final = Path(__file__).resolve().parents[2] / "seed" / "library"
_SHIPPED_INSTALLED_WITHIN_SECONDS: Final = 300.0
"""The shipped library replays its history at its first start."""
_PAGE: Final = 100
"""Items listed, and their versions labelled, per request."""


@pytest.mark.library_install
def test_the_shipped_library_reads_1_0_0_and_keeps_its_start(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    published = partial(_wait_for, within=_SHIPPED_INSTALLED_WITHIN_SECONDS)
    try:
        with _installing(settings, tmp_path, _SHIPPED_LIBRARY) as client:
            _, administrator, _, _ = _project_with_reader(client)
            library = published(partial(_published_library, client, administrator))
            started = _started_at(client, library)
            assert started is not None
            assert str(started) == _latest(client, administrator, library)
            assert _content_versions(client, administrator, library) == ["1.0.0"]
            assert _item_versions(client, administrator, library) == {"1.0.0"}

        with _installing(settings, tmp_path, _SHIPPED_LIBRARY) as client:
            administrator = _log_in_headers(client)
            assert published(partial(_published_library, client, administrator)) == library
            assert _started_at(client, library) == started
            assert _content_versions(client, administrator, library) == ["1.0.0"]
    finally:
        release_test_database(settings)


def test_a_project_pinned_before_the_library_started_keeps_its_pin(tmp_path: Path) -> None:
    """A server before the library's start installed it without one, and a project pinned
    it. The next start starts the library at its latest version, the one pinned: the pin
    stays, reads 1.0.0, and nothing is offered."""
    settings = mongo_test_settings(tmp_path)
    try:
        with _installing(settings, tmp_path) as client:
            pinning, administrator, _, _ = _project_with_reader(client)
            pinned = _wait_for(partial(_pins, client, administrator, pinning))
            library = str(_wait_for(partial(_dmw_project, client, administrator))["id"])
            _forget_start(client, library)
            assert _started_at(client, library) is None

        with _installing(settings, tmp_path) as client:
            administrator = _log_in_headers(client)
            _wait_for(partial(_published_library, client, administrator))
            started = _started_at(client, library)
            assert pinned == {library: str(started)}
            _reconcile(client, library)
            assert _pins(client, administrator, pinning) == pinned
            assert _open_offers(client, administrator, pinning) == []
            labelled = client.get(
                f"/api/projects/{pinning}/version-labels",
                params={"collection_version": str(started)},
                headers=administrator,
            )
            assert labelled.status_code == 200, labelled.text
            assert [at(entry, "label", "version") for entry in labelled.json()] == ["1.0.0"]
    finally:
        release_test_database(settings)


def _starts(client: TestClient) -> ProjectStartService:
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    return resources.content.project_starts


def _started_at(client: TestClient, project_id: str) -> CollectionVersionRef | None:
    """The project's start, as its start owner records it."""
    assert client.portal is not None
    return client.portal.call(_starts(client).started_at, ProjectId.parse(project_id))


def _forget_start(client: TestClient, library: str) -> None:
    """The library's content as a server before its start left it: without one."""
    started = _started_at(client, library)
    assert started is not None
    starts = _starts(client)
    store = starts._context.open_store(started.collection_id)  # noqa: SLF001 - an older state
    store.update_references(
        [ReferenceUpdate(PROJECT_START_REFERENCE, expected=started.commit, new=None)]
    )


def _item_versions(client: TestClient, headers: dict[str, str], project_id: str) -> set[str]:
    """The labels of every item at the project's latest version."""
    versions: set[str] = set()
    offset = 0
    while True:
        listing = client.get(
            f"/api/projects/{project_id}/content/items",
            params={"offset": offset, "limit": _PAGE},
            headers=headers,
        )
        assert listing.status_code == 200, listing.text
        references = [str(at(item, "reference")) for item in each(listing.json(), "items")]
        labelled = client.get(
            f"/api/projects/{project_id}/version-labels",
            params={"item_version": references},
            headers=headers,
        )
        assert labelled.status_code == 200, labelled.text
        versions.update(str(at(entry, "label", "version")) for entry in labelled.json())
        offset += len(references)
        if offset >= int(str(at(listing.json(), "total_item_count"))):
            return versions
