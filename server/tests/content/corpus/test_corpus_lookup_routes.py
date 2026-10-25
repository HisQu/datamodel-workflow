"""Corpus routes the web app needs beyond M1: a document's latest version by its ID alone,
the current segmentation in the corpus response, and a segmentation change imported
together with a JSON Lines file as one version. Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.kernel.json_forms import compact_json_text
from tests.api.account_signup import verify_and_approve
from tests.content.fictional_corpora import (
    FLAT_SEGMENTATION,
    REGISTER_SEGMENTATION,
    REGISTER_WITH_SENTENCES_SEGMENTATION,
)
from tests.content.mongo_support import (
    GAPS_TEST_DATABASE_PREFIX,
    SETUP_TOKEN,
    drop_test_database,
    mongo_test_settings,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2 as httpx

    from dmw.content.public.corpus import SegmentationConfiguration

pytestmark = pytest.mark.mongo_integration

ADMINISTRATOR_EMAIL: Final = "ada.fictional@example.invalid"
OUTSIDER_EMAIL: Final = "cai.fictional@example.invalid"
PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional

ENTRY_ONE: Final = "Ortwin Fabelmann, cleric.\n1. Asks for a benefice; granted."
ENTRY_TWO: Final = "Imma Erfunden, abbess.\n1. Asks for protection; refused."


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path, database_prefix=GAPS_TEST_DATABASE_PREFIX)
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        drop_test_database(settings)


def _log_in(client: TestClient, email: str) -> dict[str, str]:
    session = client.post(
        "/api/accounts/sessions", json={"email": email, "password": PASSWORD, "transport": "bearer"}
    )
    assert session.status_code == 201, session.text
    return {"Authorization": f"Bearer {session.json()['session_token']}"}


def _administrator(client: TestClient) -> dict[str, str]:
    created = client.post(
        "/api/accounts/first-administrator",
        json={
            "setup_token": SETUP_TOKEN,
            "email": ADMINISTRATOR_EMAIL,
            "password": PASSWORD,
            "display_name": "Ada Fictional",
        },
    )
    assert created.status_code == 201, created.text
    return _log_in(client, ADMINISTRATOR_EMAIL)


def _outsider(client: TestClient, administrator: dict[str, str]) -> dict[str, str]:
    """A member of no project."""
    invitation = client.post(
        "/api/accounts/invitations",
        headers=administrator,
        json={"email": OUTSIDER_EMAIL, "account_role": "member", "membership": None},
    )
    assert invitation.status_code == 201, invitation.text
    accepted = client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": invitation.json()["acceptance_token"],
            "password": PASSWORD,
            "display_name": "Cai Fictional",
        },
    )
    assert accepted.status_code == 201, accepted.text
    verify_and_approve(client, OUTSIDER_EMAIL, administrator)
    return _log_in(client, OUTSIDER_EMAIL)


def _corpus(
    client: TestClient, headers: dict[str, str], segmentation: SegmentationConfiguration
) -> str:
    project = client.post("/api/projects", json={"name": "Fictional project"}, headers=headers)
    assert project.status_code == 201, project.text
    corpus = client.post(
        f"/api/projects/{project.json()['id']}/corpora",
        json={"name": "Fictional register", "segmentation": segmentation.model_dump()},
        headers=headers,
    )
    assert corpus.status_code == 201, corpus.text
    corpus_id: str = corpus.json()["corpus_id"]
    return corpus_id


def _import_json_lines(
    client: TestClient,
    headers: dict[str, str],
    corpus_id: str,
    texts_by_key: dict[str, str],
    *,
    segmentation: SegmentationConfiguration | None = None,
) -> httpx.Response:
    """Import as `upsert`; `segmentation` replaces the corpus's in the same version."""
    parameters = {"mode": "upsert"}
    if segmentation is not None:
        parameters["segmentation"] = segmentation.model_dump_json()
    imported = client.post(
        f"/api/corpora/{corpus_id}/imports/json-lines",
        params=parameters,
        content="".join(
            compact_json_text({"key": key, "text": text}) + "\n"
            for key, text in texts_by_key.items()
        ),
        headers={**headers, "Content-Type": "application/x-ndjson"},
    )
    assert imported.status_code == 200, imported.text
    return imported


def test_latest_document_version_follows_reimports_and_needs_read_permission(
    client: TestClient,
) -> None:
    administrator = _administrator(client)
    corpus_id = _corpus(client, administrator, REGISTER_SEGMENTATION)
    first = _import_json_lines(client, administrator, corpus_id, {"1/1": ENTRY_ONE})
    (item_id,) = first.json()["added_item_ids"]
    _import_json_lines(client, administrator, corpus_id, {"1/1": f"{ENTRY_ONE} Amended."})
    newest = _import_json_lines(client, administrator, corpus_id, {"1/2": ENTRY_TWO})
    outsider = _outsider(client, administrator)

    latest = client.get(f"/api/content/documents/{item_id}/latest", headers=administrator)
    denied = client.get(f"/api/content/documents/{item_id}/latest", headers=outsider)

    assert latest.status_code == 200, latest.text
    assert latest.json()["corpus_version"] == newest.json()["version"]
    document = client.get(
        f"/api/content/documents/{latest.json()['reference']}", headers=administrator
    )
    assert document.json()["text"] == f"{ENTRY_ONE} Amended."
    assert denied.status_code == 403
    assert denied.json()["code"] == "permission_denied"


def test_segmentation_and_documents_import_as_one_version(client: TestClient) -> None:
    administrator = _administrator(client)
    corpus_id = _corpus(client, administrator, FLAT_SEGMENTATION)
    _import_json_lines(client, administrator, corpus_id, {"1/1": ENTRY_ONE})
    versions_before = client.get(f"/api/corpora/{corpus_id}/versions", headers=administrator).json()

    imported = _import_json_lines(
        client,
        administrator,
        corpus_id,
        {"1/2": ENTRY_TWO},
        segmentation=REGISTER_WITH_SENTENCES_SEGMENTATION,
    ).json()

    versions_after = client.get(f"/api/corpora/{corpus_id}/versions", headers=administrator).json()
    assert imported["segmentation_changed"] is True
    assert [version["reference"] for version in versions_after] == [
        imported["version"],
        *(version["reference"] for version in versions_before),
    ]
    commit = imported["version"].split("@")[1]
    listing = client.get(
        f"/api/corpora/{corpus_id}/versions/{commit}/documents", headers=administrator
    ).json()
    # "1/1" was not in this import; the new segmentation cut it anew all the same.
    assert [entry["key"] for entry in listing["documents"]] == ["1/1", "1/2"]
    last_clauses = [
        client.get(
            f"/api/content/documents/{entry['reference']}/segments/subentry.1/clause.2",
            headers=administrator,
        ).json()["text"]
        for entry in listing["documents"]
    ]
    assert last_clauses == ["granted.", "refused."]


def test_corpus_response_carries_the_segmentation_of_its_latest_version(
    client: TestClient,
) -> None:
    administrator = _administrator(client)
    corpus_id = _corpus(client, administrator, FLAT_SEGMENTATION)
    created = client.get(f"/api/corpora/{corpus_id}", headers=administrator).json()

    _import_json_lines(
        client, administrator, corpus_id, {"1/1": ENTRY_ONE}, segmentation=REGISTER_SEGMENTATION
    )

    changed = client.get(f"/api/corpora/{corpus_id}", headers=administrator).json()
    assert created["segmentation"] == FLAT_SEGMENTATION.model_dump(mode="json")
    assert changed["segmentation"] == REGISTER_SEGMENTATION.model_dump(mode="json")


def test_entry_search_pages_exact_version_and_checks_permissions(client: TestClient) -> None:
    # Spec: M3-9-C7 requires bounded key matches against the selected corpus version.
    administrator = _administrator(client)
    corpus = _corpus(client, administrator, FLAT_SEGMENTATION)
    imported = _import_json_lines(
        client, administrator, corpus, {"entry-1": ENTRY_ONE, "entry-10": ENTRY_TWO}
    )
    commit = imported.json()["version"].split("@", 1)[1]
    path = f"/api/corpora/{corpus}/versions/{commit}/documents"
    exact = client.get(path, headers=administrator, params={"query": "entry-1", "limit": 1})
    assert exact.status_code == 200, exact.text
    assert [entry["key"] for entry in exact.json()["documents"]] == ["entry-1"]
    assert exact.json()["total_document_count"] == 1
    page = client.get(
        path, headers=administrator, params={"query": "entry-", "offset": 1, "limit": 1}
    )
    assert [entry["key"] for entry in page.json()["documents"]] == ["entry-10"]
    assert page.json()["total_document_count"] == 2
    outsider = _outsider(client, administrator)
    assert client.get(path, headers=outsider, params={"query": "entry-1"}).status_code == 403
    assert client.get(path, headers=administrator, params={"offset": -1}).status_code == 422
