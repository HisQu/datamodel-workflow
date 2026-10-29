"""The content routes end to end: a fictional corpus imports and its documents and
segments open by `ID @ version` (milestone M1), with problem details on every failure."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.mongo_support import SETUP_TOKEN, mongo_test_settings, release_test_database

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration

ADMINISTRATOR_EMAIL = "ada.fictional@example.invalid"
ADMINISTRATOR_PASSWORD = "correct horse battery staple"  # noqa: S105 - fictional


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def _log_in(client: TestClient) -> dict[str, str]:
    created = client.post(
        "/api/accounts/first-administrator",
        json={
            "setup_token": SETUP_TOKEN,
            "email": ADMINISTRATOR_EMAIL,
            "password": ADMINISTRATOR_PASSWORD,
            "display_name": "Ada Fictional",
        },
    )
    assert created.status_code == 201, created.text
    session = client.post(
        "/api/accounts/sessions",
        json={
            "email": ADMINISTRATOR_EMAIL,
            "password": ADMINISTRATOR_PASSWORD,
            "transport": "bearer",
        },
    )
    assert session.status_code in {200, 201}, session.text
    return {"Authorization": f"Bearer {session.json()['session_token']}"}


def test_fictional_corpus_imports_and_opens_by_reference(client: TestClient) -> None:
    headers = _log_in(client)
    project = client.post("/api/projects", json={"name": "Fictional project"}, headers=headers)
    assert project.status_code == 201, project.text
    corpus = client.post(
        f"/api/projects/{project.json()['id']}/corpora",
        json={"name": "Fictional register", "segmentation": REGISTER_SEGMENTATION.model_dump()},
        headers=headers,
    )
    assert corpus.status_code == 201, corpus.text
    corpus_id = corpus.json()["corpus_id"]

    imported = client.post(
        f"/api/corpora/{corpus_id}/imports",
        json={
            "mode": "replace_all",
            "expected_version": corpus.json()["latest_version"].split("@")[1],
            "segmentation": None,
            "documents": [
                {
                    "key": "2/1",
                    "text": "Hilde Ausgedacht, nun.\n1. Asks for a relic.\n2. Asks again.",
                }
            ],
        },
        headers=headers,
    )
    assert imported.status_code == 200, imported.text
    appended = client.post(
        f"/api/corpora/{corpus_id}/imports/json-lines",
        params={"mode": "upsert"},
        content=b'{"key": "2/2", "text": "Gerold Erdacht, monk.\\n1. Asks for leave."}\n',
        headers={**headers, "Content-Type": "application/x-ndjson"},
    )
    assert appended.status_code == 200, appended.text
    versions = client.get(f"/api/corpora/{corpus_id}/versions", headers=headers).json()
    assert [version["reference"] for version in versions][:2] == [
        appended.json()["version"],
        imported.json()["version"],
    ]
    commit = imported.json()["version"].split("@")[1]
    listing = client.get(f"/api/corpora/{corpus_id}/versions/{commit}/documents", headers=headers)
    (entry,) = listing.json()["documents"]

    document = client.get(f"/api/content/documents/{entry['reference']}", headers=headers)
    segment = client.get(
        f"/api/content/documents/{entry['reference']}/segments/subentry.2", headers=headers
    )

    assert document.status_code == 200, document.text
    assert document.json()["key"] == "2/1"
    # The corpus that holds it, which a start on it binds (BA16-07).
    assert document.json()["corpus_id"] == corpus_id
    assert [child["path"] for child in document.json()["segments"]["children"]] == [
        "head",
        "subentry.1",
        "subentry.2",
    ]
    assert segment.json()["text"] == "2. Asks again."


def test_failures_are_problem_details(client: TestClient) -> None:
    headers = _log_in(client)
    unknown = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@3b18e512dba79e4c8300dd08aeb37f8e728b8dad"

    unauthenticated = client.get(f"/api/content/documents/{unknown}")
    malformed = client.get("/api/content/documents/not-a-reference", headers=headers)
    missing = client.get(f"/api/content/documents/{unknown}", headers=headers)

    assert unauthenticated.json()["code"] == "authentication_required"
    assert malformed.status_code == 400
    assert malformed.json()["code"] == "invalid_version_reference"
    assert missing.status_code == 404
    assert missing.json()["details"]["resource_kind"] == "item_version"
