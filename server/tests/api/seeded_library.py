"""The seeded library, built once per session and copied into each test that starts from it
(`tests/stored_state.py`): the API tests' extraction and capture worlds, and the end-to-end runs
of every library Workflow (tests/e2e/library_project.py). tests/conftest.py loads this as a
plugin. Under xdist each worker that runs a consumer builds it once, on its own leased database:
on one worker, the end-to-end runs held a shard 17 test-minutes in a row (merge gate 65327ec84,
1 Dec 2026)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.companion_captures_setup import SeededLibrary, capture_database
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import build_api_world
from tests.stored_state import StoredState

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from tests.api.threads_setup import ApiWorld


@pytest.fixture(scope="session")
def seeded_library(tmp_path_factory: pytest.TempPathFactory) -> SeededLibrary:
    """The capture world's server up to its seeded library, stopped and stored for copies."""
    directory = tmp_path_factory.mktemp("seeded-library")
    with capture_database(directory) as settings:
        with TestClient(create_app(settings)) as client:
            api = build_api_world(client, model=MODEL)
            library_project_id = seed_library(api)
        return SeededLibrary(StoredState.read(settings, directory), api, library_project_id)


@pytest.fixture
def library_world(tmp_path: Path, seeded_library: SeededLibrary) -> Iterator[ApiWorld]:
    """A server of the test's own on a copy of the seeded library, not yet bound to it."""
    with seeded_library.restored(tmp_path) as world:
        yield world
