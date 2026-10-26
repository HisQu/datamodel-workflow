"""Fixtures of the knowledge-data HTTP world: every module real on a disposable MongoDB, the
IRI base of the tests, and a Graph Store stand-in as the export target. A module that needs
another world (instance data) defines its own `api_world`. Helpers: `knowledge_world.py`."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.api.routes.data.knowledge_world import IRI_BASE
from tests.api.threads_setup import SERVER_ORIGIN, build_api_world
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn
from tests.support import unused_local_port

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from tests.api.threads_setup import ApiWorld


@pytest.fixture
def stand_in() -> Iterator[GraphStoreStandIn]:
    with GraphStoreStandIn(unused_local_port(), token=None) as running:
        yield running


@pytest.fixture
def settings(tmp_path: Path, stand_in: GraphStoreStandIn) -> DmwSettings:
    return mongo_test_settings(
        tmp_path,
        database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX,
        extra_configuration=(
            "[threads]\n"
            f'[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f'[data.identifiers]\niri_base = "{IRI_BASE}"\n'
            "[data.exports]\nrequest_timeout_seconds = 5\n"
            "[[data.exports.targets]]\n"
            'id = "nrese-stand-in"\ntitle = "NRESE stand-in"\nkind = "graph_store"\n'
            f'endpoint = "{stand_in.endpoint}"\nbearer_token = ""\n'
            # Curators are assigned explicitly here: who may accept is the subject.
            f"{CREATOR_CURATES_NOTHING}"
        ),
    )


@pytest.fixture
def api_world(settings: DmwSettings) -> Iterator[ApiWorld]:
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        drop_test_database(settings)
