"""The HTTP side of ingestion as a process: a connector's upload of a large tool output
needs the turn's token (processes.md P-7), and corpus change sets are listed and read in
the corpus's project, and merged only by a curator of the corpus (Q-30). Fictional only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.content.corpus.test_corpus_lookup_routes import _administrator, _corpus
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration

TURN_ID = "0192f0d0-8888-7000-8000-000000000001"


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def test_an_upload_needs_the_turns_token(client: TestClient) -> None:
    path = f"/api/connector/tool-uploads/{TURN_ID}/corpus"

    assert client.put(path, content=b"{}\n").status_code == 401
    refused = client.put(path, content=b"{}\n", headers={"Authorization": "Bearer dmwt_made-up"})
    assert refused.status_code == 401
    assert refused.headers["www-authenticate"].startswith("Bearer")


def test_corpus_change_sets_are_read_in_the_project_and_unknown_ones_are_not_found(
    client: TestClient,
) -> None:
    administrator = _administrator(client)
    corpus_id = _corpus(client, administrator, REGISTER_SEGMENTATION)
    corpus = client.get(f"/api/corpora/{corpus_id}", headers=administrator).json()

    listed = client.get(
        f"/api/projects/{corpus['project_id']}/corpus-change-sets", headers=administrator
    )
    assert listed.status_code == 200, listed.text
    assert listed.json() == []
    missing = client.get(
        "/api/content/corpus-change-sets/0192f0d0-9999-7000-8000-000000000009",
        headers=administrator,
    )
    assert missing.status_code == 404
    administrator_id = _user_id(client, administrator)
    access = client.get(f"/api/projects/{corpus['project_id']}/access", headers=administrator)
    (curators,) = (group for group in access.json()["groups"] if group["system"] == "curators")
    assert administrator_id in curators["member_ids"]
    assert {"permission": "curate", "item_kind": "corpus"} in curators["effective"], (
        "the project's creator curates its corpora through Curators (creator_curates)"
    )
    # A whole kind is curated through a group; a curator assignment names one item.
    kind_wide = client.post(
        f"/api/projects/{corpus['project_id']}/curators",
        headers=administrator,
        json={"user_id": administrator_id, "item_kind": "corpus", "item_id": None},
    )
    assert kind_wide.status_code == 422, kind_wide.text


def _user_id(client: TestClient, headers: dict[str, str]) -> str:
    session = client.get("/api/accounts/sessions/current", headers=headers)
    assert session.status_code == 200, session.text
    user_id: str = session.json()["user"]["id"]
    return user_id
