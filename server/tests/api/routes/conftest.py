"""The capture world's seeded library, built once per session; see `tests/stored_state.py`."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.accounts.test_companion_identity import FakeEngine
from tests.api.companion_captures_setup import SeededLibrary, capture_settings
from tests.api.library_extraction import seed_library
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import build_api_world
from tests.content.mongo_support import drop_test_database
from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn
from tests.stored_state import StoredState
from tests.support import clear_dmw_environment, unused_local_port


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Under pytest-xdist, the tests on the seeded library share one worker: it is seeded once."""
    for item in items:
        if "seeded_library" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.xdist_group("seeded_library"))


@pytest.fixture(scope="session")
def seeded_library(tmp_path_factory: pytest.TempPathFactory) -> SeededLibrary:
    """The capture world's server up to its seeded library, stopped and stored for copies."""
    directory = tmp_path_factory.mktemp("seeded-library")
    with pytest.MonkeyPatch.context() as patch:
        # Session fixtures start before the autouse `isolated_environment`.
        clear_dmw_environment(patch)
        patch.setattr("dmw.accounts.services.module.HydraEngine", lambda _url: FakeEngine())
        with GraphStoreStandIn(unused_local_port(), token=None) as stand_in:
            settings = capture_settings(directory, stand_in.endpoint)
            try:
                with TestClient(create_app(settings)) as client:
                    api = build_api_world(client, model=MODEL)
                    library_project_id = seed_library(api)
                state = StoredState.read(settings, directory)
            finally:
                drop_test_database(settings)
    return SeededLibrary(state, api, library_project_id)
