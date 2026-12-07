"""The end-to-end tests' server: the real app over a disposable test MongoDB, its connector hub
reachable by the fake connector (`tests.api.threads_setup`). The library world after an
extraction is built once per session and copied into each test that starts from it
(`tests/stored_state.py`)."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.companion_captures_setup import SeededLibrary, StoppedServer, capture_database
from tests.api.threads_setup import SERVER_ORIGIN, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.e2e.test_library_redesign_knowledge_runs import (
    test_extraction_new_plans_runs_its_unit_and_accepts_the_vita_in_one_decision as extract_a_vita,
)
from tests.stored_state import StoredState

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from tests.api.threads_setup import ApiWorld


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


@pytest.fixture(scope="session")
def extracted_vita(
    tmp_path_factory: pytest.TempPathFactory, seeded_library: SeededLibrary
) -> StoppedServer:
    """The library world once Extraction (new) accepted Ortwin's vita (`extract_a_vita`),
    stopped and stored: where every Run erasure test starts. Each ran it, 18 s apiece (merge
    gate speed report, 7 Dec 2026)."""
    directory = tmp_path_factory.mktemp("extracted-vita")
    with capture_database(directory, seeded_library.state) as settings:
        with TestClient(create_app(settings)) as client:
            api = seeded_library.api
            world = replace(api, client=client, thread_body=deepcopy(api.thread_body))
            extract_a_vita(world, seeded_library)
        return StoppedServer(StoredState.read(settings, directory), world)


@pytest.fixture
def extracted_world(tmp_path: Path, extracted_vita: StoppedServer) -> Iterator[ApiWorld]:
    """A server of the test's own on a copy of the library world after the extraction."""
    with extracted_vita.restored(tmp_path) as world:
        yield world
