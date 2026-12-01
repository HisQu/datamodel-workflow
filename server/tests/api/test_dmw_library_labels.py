"""Spec: the DMW library starts once, at the end of its first load, so every new server reads
it at 1.0.0, as a whole and each item, whatever history that load replayed (ADR-0033 D2;
F29: "initial version on first project start at 1.0.0 for all things"; MA-C7, Johannes 28
Oct: "yes make it 1.0.0"). A later start keeps that start, and a project that pinned the
library on a server that recorded none keeps its pin. MongoDB; fictional people."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest

from dmw.content.versioning.ports import ReferenceUpdate
from dmw.content.versioning.repository_layout import PROJECT_START_REFERENCE
from tests.api.shipped_library import (
    SHIPPED_LIBRARY_GROUP,
    ShippedLibraryStarts,
    project_starts,
    started_at,
)
from tests.api.test_dmw_library import (
    _dmw_project,
    _installing,
    _load_outcome,
    _log_in_headers,
    _open_offers,
    _pins,
    _reconcile,
    _wait_for,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader
from tests.support import at

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient

pytestmark = pytest.mark.mongo_integration


@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_the_shipped_library_reads_1_0_0_and_keeps_its_start(
    shipped_library_starts: ShippedLibraryStarts,
) -> None:
    first, second = shipped_library_starts.first, shipped_library_starts.second
    assert first.started is not None
    assert str(first.started) == first.latest
    assert first.content_versions == ["1.0.0"]
    assert first.item_versions == {"1.0.0"}

    assert second.library == first.library
    assert second.started == first.started
    assert second.content_versions == ["1.0.0"]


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
            assert started_at(client, library) is None

        with _installing(settings, tmp_path) as client:
            administrator = _log_in_headers(client)
            outcome = _load_outcome(client, administrator)
            assert outcome["state"] == "installed", outcome["reason"]
            started = started_at(client, library)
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


def _forget_start(client: TestClient, library: str) -> None:
    """The library's content as a server before its start left it: without one."""
    started = started_at(client, library)
    assert started is not None
    starts = project_starts(client)
    store = starts._context.open_store(started.collection_id)  # noqa: SLF001 - an older state
    store.update_references(
        [ReferenceUpdate(PROJECT_START_REFERENCE, expected=started.commit, new=None)]
    )
