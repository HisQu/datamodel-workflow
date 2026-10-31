"""The seeded library and the released capture world, each built once per session and copied
into each test that starts from it; see `tests/stored_state.py`. Under xdist their consumers
share one worker (`tests/conftest.py`), so each is built once."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.companion_captures_setup import (
    ReleasedWorld,
    SeededLibrary,
    capture_database,
    release,
)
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


@pytest.fixture(scope="session")
def released_world(
    tmp_path_factory: pytest.TempPathFactory, seeded_library: SeededLibrary
) -> ReleasedWorld:
    """The capture world up to its release and linked historians, stopped and stored before
    any export: the Graph Store stand-in a test exports to lives only as long as the test."""
    directory = tmp_path_factory.mktemp("released-world")
    with capture_database(directory, seeded_library.state) as settings:
        with TestClient(create_app(settings)) as client:
            api = replace(seeded_library.api, client=client)
            released = release(api, seeded_library.library_project_id)
        return ReleasedWorld(StoredState.read(settings, directory), api, released)


@pytest.fixture
def library_world(tmp_path: Path, seeded_library: SeededLibrary) -> Iterator[ApiWorld]:
    """A server of the test's own on a copy of the seeded library, not yet bound to it."""
    with seeded_library.restored(tmp_path) as world:
        yield world
