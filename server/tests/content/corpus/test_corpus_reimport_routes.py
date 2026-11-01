"""Importing directly into a corpus that holds documents needs a curator of the corpus
(Q-30, security review M-4); a contributor makes the first import, or proposes a corpus
change set. Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from tests.api.account_signup import verify_and_approve
from tests.api.project_groups import project_group_id
from tests.api.threads_setup import SEGMENTATION
from tests.content.mongo_support import (
    SETUP_TOKEN,
    mongo_test_settings,
    release_test_database,
)
from tests.content.versioning.test_change_set_routes import PASSWORD, _log_in

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

ADMINISTRATOR_EMAIL: Final = "ada.fictional@example.invalid"
CONTRIBUTOR_EMAIL: Final = "cy.fictional@example.invalid"


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    # The shipped default: the project's creator curates its corpora (creator_curates).
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def _people(client: TestClient) -> tuple[str, dict[str, str], dict[str, str]]:
    """A project its creator curates, and a contributor who curates nothing."""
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
    administrator, _ = _log_in(client, ADMINISTRATOR_EMAIL)
    project = client.post("/api/projects", json={"name": "Fictional"}, headers=administrator)
    assert project.status_code == 201, project.text
    project_id: str = project.json()["id"]
    invitation = client.post(
        "/api/accounts/invitations",
        headers=administrator,
        json={
            "email": CONTRIBUTOR_EMAIL,
            "account_role": "member",
            "groups": [
                project_group_id(client, administrator, project_id, SystemGroup.CONTRIBUTORS)
            ],
        },
    )
    assert invitation.status_code == 201, invitation.text
    accepted = client.post(
        "/api/accounts/invitations/acceptance",
        json={
            "acceptance_token": invitation.json()["acceptance_token"],
            "password": PASSWORD,
            "display_name": "Cy Fictional",
        },
    )
    assert accepted.status_code == 201, accepted.text
    verify_and_approve(client, CONTRIBUTOR_EMAIL, administrator)
    contributor, _ = _log_in(client, CONTRIBUTOR_EMAIL)
    return project_id, administrator, contributor


def _import(text: str) -> dict[str, JsonValue]:
    return {
        "mode": "replace_all",
        "expected_version": None,
        "segmentation": None,
        "documents": [{"key": "1/1", "text": text, "metadata": {}}],
    }


def test_only_a_corpus_curator_imports_into_a_corpus_with_documents(client: TestClient) -> None:
    project_id, administrator, contributor = _people(client)
    corpus = client.post(
        f"/api/projects/{project_id}/corpora",
        json={"name": "Fictional register", "segmentation": SEGMENTATION},
        headers=contributor,
    )
    assert corpus.status_code == 201, corpus.text
    imports = f"/api/corpora/{corpus.json()['corpus_id']}/imports"

    first = client.post(imports, json=_import("Ortwin Fabelmann, cleric."), headers=contributor)
    assert first.status_code == 200, first.text

    replaced = client.post(imports, json=_import("Nobody at all."), headers=contributor)
    assert replaced.status_code == 403, replaced.text
    assert replaced.json()["code"] == "permission_denied"
    lines = client.post(
        f"{imports}/json-lines?mode=replace_all",
        content=b'{"key": "1/1", "text": "Nobody at all.", "metadata": {}}\n',
        headers={**contributor, "Content-Type": "application/x-ndjson"},
    )
    assert lines.status_code == 403, lines.text

    curated = client.post(imports, json=_import("Ortwin Fabelmann, priest."), headers=administrator)
    assert curated.status_code == 200, curated.text
