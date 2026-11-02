"""The released capture world, built once per session on the seeded library
(`tests/api/seeded_library.py`) and copied into each test that starts from it; see
`tests/stored_state.py`. Under xdist its consumers share one worker (`tests/conftest.py`), so
it is built once."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.companion_captures_setup import (
    ReleasedWorld,
    SeededLibrary,
    capture_database,
    release,
)
from tests.stored_state import StoredState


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
