"""M3-2 review routes: bounded pages, exact evidence, permissions and stale heads."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.resources import ApplicationResources
from dmw.content.domain.change_sets import ChangeSetOrigin
from dmw.content.domain.corpus_imports import SourceVersionChange
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.kernel.ids import CollectionId, UserId
from tests.content.corpus.test_corpus_lookup_routes import _administrator, _corpus, _outsider
from tests.content.corpus.test_corpus_segment_changes import NEW_TEXT, OLD_TEXT, PROVENANCE
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.mongo_support import mongo_test_settings, release_test_database

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as test_client:
            yield test_client
    finally:
        release_test_database(settings)


def test_segment_review_pages_are_authorized_bounded_and_pinned(client: TestClient) -> None:
    administrator = _administrator(client)
    corpus_id = CollectionId.parse(_corpus(client, administrator, REGISTER_SEGMENTATION))
    actor = UserId.parse(
        client.get("/api/accounts/sessions/current", headers=administrator).json()["user"]["id"]
    )
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)

    async def propose() -> tuple[str, str, str]:
        await resources.content.corpora.import_documents(
            corpus_id=corpus_id,
            actor=actor,
            expected_version=None,
            request=CorpusImportRequest(
                (CorpusImportRecord(key="fixture", text=OLD_TEXT),), ImportMode.REPLACE_ALL, None
            ),
        )
        view = await resources.content.corpus_change_sets.propose_import(
            corpus_id=corpus_id,
            actor=actor,
            title="Fictional update",
            request=CorpusImportRequest(
                (CorpusImportRecord(key="fixture", text=NEW_TEXT),), ImportMode.REPLACE_ALL, None
            ),
            origin=ChangeSetOrigin(()),
            provenance=PROVENANCE,
        )
        assert view is not None
        return str(view.record.change_set_id), str(view.documents[0].item_id), str(view.head)

    assert client.portal is not None
    change_set, item_id, head = client.portal.call(propose)
    root = f"/api/content/corpus-change-sets/{change_set}"
    segments_path = f"{root}/documents/{item_id}/segments"
    diff_path = f"{root}/documents/{item_id}/text-diff"
    page = client.get(
        segments_path,
        headers=administrator,
        params={"reviewed_head": head, "offset": 1, "limit": 1},
    )
    assert page.status_code == 200, page.text
    body = page.json()
    assert body["counts"] == {"added": 0, "modified": 1, "removed": 0, "unchanged": 2, "total": 3}
    assert body["next_offset"] == 2
    changed = body["segments"][0]
    assert changed["path"] == "subentry.1"
    assert changed["old"]["reference"].endswith("#subentry.1")
    assert changed["old"]["text_sha256"] != changed["new"]["text_sha256"]
    diff = client.get(
        diff_path,
        headers=administrator,
        params={"reviewed_head": head, "path": "subentry.1", "limit": 2},
    )
    assert diff.status_code == 200, diff.text
    assert diff.json()["removed"] == "Gr"
    assert diff.json()["added"] == "Re"
    assert diff.json()["next_offset"] == 2
    for path in (root, segments_path, diff_path):
        assert (
            client.get(path, params={"reviewed_head": "f" * 40}, headers=administrator).status_code
            == 409
        )
        assert (
            client.get(
                path, params={"reviewed_head": head, "limit": 501}, headers=administrator
            ).status_code
            == 422
        )
        assert (
            client.get(
                path, params={"reviewed_head": head, "offset": -1}, headers=administrator
            ).status_code
            == 422
        )
    outsider = _outsider(client, administrator)
    for path in (root, segments_path, diff_path):
        assert client.get(path, params={"reviewed_head": head}, headers=outsider).status_code == 403


@pytest.mark.parametrize("old", [None, "a" * 40])
def test_import_view_keeps_server_recorded_source_commits(
    client: TestClient, old: str | None
) -> None:
    """Spec: M3-1 exposes the hosted source's recorded old/new commits to its curator."""
    administrator = _administrator(client)
    corpus_id = CollectionId.parse(_corpus(client, administrator, REGISTER_SEGMENTATION))
    actor = UserId.parse(
        client.get("/api/accounts/sessions/current", headers=administrator).json()["user"]["id"]
    )
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    source_id = str(CollectionId.generate())

    async def propose() -> str:
        # Only a tool turn proposes a corpus import over HTTP; isolate the view contract here.
        view = await resources.content.corpus_change_sets.propose_import(
            corpus_id=corpus_id,
            actor=actor,
            title="Import the fictional hosted source",
            request=CorpusImportRequest(
                (CorpusImportRecord(key="fixture", text=NEW_TEXT),), ImportMode.REPLACE_ALL, None
            ),
            origin=ChangeSetOrigin(()),
            provenance=replace(
                PROVENANCE, source_version=SourceVersionChange(source_id, old, "b" * 40)
            ),
        )
        assert view is not None
        return str(view.record.change_set_id)

    assert client.portal is not None
    change_set = client.portal.call(propose)
    response = client.get(f"/api/content/corpus-change-sets/{change_set}", headers=administrator)
    assert response.status_code == 200, response.text
    assert response.json()["provenance"]["source_version"] == {
        "source_id": source_id,
        "old": old,
        "new": "b" * 40,
        "seed": None,
    }
