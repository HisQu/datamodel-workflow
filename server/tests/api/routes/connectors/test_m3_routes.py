"""HTTP routes added in M3: pairing a connector by device authorization, managing it, and
searching a corpus within project permissions. Fictional people, devices and texts only."""

from __future__ import annotations

import base64
from typing import TYPE_CHECKING, Final

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.account_signup import verify_and_approve
from tests.content.mongo_support import (
    M3_TEST_DATABASE_PREFIX,
    SETUP_TOKEN,
    drop_test_database,
    mongo_test_settings,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration

SERVER_ORIGIN: Final = "https://dmw.example.invalid"
ADMINISTRATOR_EMAIL: Final = "ada.fictional@example.invalid"
OUTSIDER_EMAIL: Final = "cai.fictional@example.invalid"
PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional
ENTRY: Final = "Ortwin Fabelmann, cleric.\n1. Asks for a benefice in Sonstwo; granted."


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=M3_TEST_DATABASE_PREFIX,
        extra_configuration=f'[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"',
    )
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


def test_connector_is_paired_by_approving_its_code_and_can_be_revoked(
    client: TestClient,
) -> None:
    administrator = _administrator(client)
    public_key = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    started = client.post(
        "/api/connectors/device-authorizations",
        json={
            "public_key": base64.urlsafe_b64encode(public_key).rstrip(b"=").decode(),
            "label": "Fictional laptop",
            "platform": {"os": "linux", "arch": "x64"},
            "connector_version": "0.1.0",
        },
    )
    assert started.status_code == 201, started.text
    codes = started.json()
    poll = {"device_code": codes["device_code"]}

    pending = client.post("/api/connectors/device-authorizations/poll", json=poll)
    shown = client.get(
        "/api/connectors/device-authorizations/lookup",
        params={"user_code": codes["user_code"].lower()},
        headers=administrator,
    )
    approved = client.post(
        f"/api/connectors/device-authorizations/{codes['user_code']}/approve", headers=administrator
    )
    listed = client.get("/api/connectors", headers=administrator)
    refresh_path = f"/api/connectors/{approved.json()['connector_id']}/capabilities/refresh"
    offline = client.post(refresh_path, json={"agent_id": None}, headers=administrator)
    foreign = client.post(refresh_path, json={}, headers=_outsider(client, administrator))
    revoked = client.delete(
        f"/api/connectors/{approved.json()['connector_id']}", headers=administrator
    )

    assert codes["verification_uri"] == f"{SERVER_ORIGIN}/connectors/pair"
    assert codes["device_code"].startswith("dmwd_")
    assert pending.json()["status"] == "pending"
    assert shown.json()["device"]["label"] == "Fictional laptop"
    assert approved.status_code == 201, approved.text
    assert [entry["connector_id"] for entry in listed.json()] == [approved.json()["connector_id"]]
    assert revoked.json()["state"] == "revoked"
    assert (offline.status_code, offline.json()["code"]) == (409, "connector_offline")
    assert (foreign.status_code, foreign.json()["code"]) == (404, "resource_not_found")


def test_project_search_needs_read_permission_and_the_projects_own_corpora(
    client: TestClient,
) -> None:
    administrator = _administrator(client)
    project = client.post(
        "/api/projects", json={"name": "Fictional project"}, headers=administrator
    )
    corpus = client.post(
        f"/api/projects/{project.json()['id']}/corpora",
        json={
            "name": "Fictional register",
            "segmentation": {
                "format": "dmw-segmentation/1",
                "document_segment_type": "note",
                "rules": {},
            },
        },
        headers=administrator,
    )
    corpus_id = corpus.json()["corpus_id"]
    imported = client.post(
        f"/api/corpora/{corpus_id}/imports",
        json={
            "mode": "upsert",
            "expected_version": None,
            "segmentation": None,
            "documents": [{"key": "1/1", "text": ENTRY}],
        },
        headers=administrator,
    )
    assert imported.status_code == 200, imported.text
    outsider = _outsider(client, administrator)

    other = client.post("/api/projects", json={"name": "Other project"}, headers=administrator)
    search = f"/api/projects/{project.json()['id']}/search"

    found = client.get(search, params={"query": "benefice"}, headers=administrator)
    chosen = client.get(
        search, params={"query": "benefice", "corpus": corpus_id}, headers=administrator
    )
    foreign = client.get(
        f"/api/projects/{other.json()['id']}/search",
        params={"query": "benefice", "corpus": corpus_id},
        headers=administrator,
    )
    denied = client.get(search, params={"query": "benefice"}, headers=outsider)

    assert found.status_code == 200, found.text
    assert [hit["document_key"] for hit in found.json()["hits"]] == ["1/1"]
    assert found.json()["engine"]["engine"] == "mongodb_search"
    assert chosen.json()["hits"] == found.json()["hits"]
    assert (foreign.status_code, foreign.json()["code"]) == (404, "resource_not_found")
    assert denied.status_code == 403
    assert denied.json()["code"] == "permission_denied"
