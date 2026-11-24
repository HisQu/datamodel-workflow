"""Importing directly into a corpus that holds documents needs a curator of the corpus
(Q-30, security review M-4); a contributor makes the first import, and afterwards proposes
the same file as a corpus change set its curators decide (permission usability audit E4).
The form asks the corpus's import route first. Fictional people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.api.resources import ApplicationResources
from dmw.content.public.services import CorpusService
from dmw.kernel.ids import CollectionId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.api.account_signup import signed_in_invitee, verify_and_approve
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


@pytest.mark.parametrize("route", ["imports", "imports/json-lines"])
def test_a_direct_import_writes_only_onto_the_version_it_was_allowed_on(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    # The head race: the contributor is allowed a direct import on the corpus while it is
    # empty; a curator's import lands before the write. Naming that newer version does not
    # carry the write onto the filled corpus: it is refused as a stale version is.
    project_id, administrator, contributor = _people(client)
    corpus = client.post(
        f"/api/projects/{project_id}/corpora",
        json={"name": "Fictional register", "segmentation": SEGMENTATION},
        headers=contributor,
    ).json()["corpus_id"]
    imports = f"/api/corpora/{corpus}/imports"
    empty = client.get(f"/api/corpora/{corpus}/versions", headers=contributor).json()[0]["commit"]
    filled = client.post(imports, json=_import("Ortwin Fabelmann, priest."), headers=administrator)
    assert filled.status_code == 200, filled.text
    newer = str(CollectionVersionRef.parse(filled.json()["version"]).commit)
    allowed_on = CollectionVersionRef(CollectionId.parse(corpus), GitObjectId.parse(empty))

    async def latest_while_allowed(
        _self: CorpusService, _corpus: CollectionId
    ) -> CollectionVersionRef:
        return allowed_on

    with monkeypatch.context() as decided_earlier:
        decided_earlier.setattr(CorpusService, "latest_version", latest_while_allowed)
        if route == "imports":
            written = client.post(
                imports,
                json={**_import("Nobody at all."), "expected_version": newer},
                headers=contributor,
            )
        else:
            written = client.post(
                f"/api/corpora/{corpus}/{route}",
                params={"mode": "replace_all", "expected_version": newer},
                content=b'{"key": "1/1", "text": "Nobody at all.", "metadata": {}}\n',
                headers={**contributor, **JSON_LINES},
            )

    assert written.status_code == 409, written.text
    assert written.json()["code"] == "content_version_conflict"
    versions = client.get(f"/api/corpora/{corpus}/versions", headers=contributor).json()
    assert versions[0]["commit"] == newer


JSON_LINES: Final = {"Content-Type": "application/x-ndjson"}
LINE: Final = b'{"key": "1/1", "text": "Ortwin Fabelmann, deacon.", "metadata": {}}\n'


def test_a_contributor_proposes_a_reimport_that_the_corpus_curator_decides(
    client: TestClient,
) -> None:
    project_id, administrator, contributor = _people(client)
    reader_group = project_group_id(client, administrator, project_id, SystemGroup.READERS)
    reader, _ = signed_in_invitee(
        client, administrator, "bo.fictional@example.invalid", "Bo Fictional", (reader_group,)
    )
    corpus = client.post(
        f"/api/projects/{project_id}/corpora",
        json={"name": "Fictional register", "segmentation": SEGMENTATION},
        headers=contributor,
    ).json()["corpus_id"]
    route = f"/api/corpora/{corpus}/import-route"
    lines = f"/api/corpora/{corpus}/imports/json-lines"

    def route_of(headers: dict[str, str]) -> object:
        answered = client.get(route, headers=headers)
        assert answered.status_code == 200, answered.text
        return answered.json()["route"]

    assert route_of(contributor) == "direct", "a corpus without documents"
    first = client.post(
        f"/api/corpora/{corpus}/imports",
        json=_import("Ortwin Fabelmann, cleric."),
        headers=contributor,
    )
    assert first.status_code == 200, first.text
    assert (route_of(contributor), route_of(administrator)) == ("proposal", "direct")

    proposed = client.post(
        lines,
        params={"mode": "upsert", "proposal_title": "Import letters.jsonl"},
        content=LINE,
        headers={**contributor, **JSON_LINES},
    )
    assert proposed.status_code == 200, proposed.text
    change_set = proposed.json()["proposed_change_set_id"]
    seen = f"/api/content/corpus-change-sets/{change_set}"
    as_contributor = client.get(seen, headers=contributor).json()
    assert (as_contributor["may_review"], as_contributor["provenance"]) == (False, None)
    assert as_contributor["counts"]["modified"] == 1
    assert client.get(seen, headers=administrator).json()["may_review"] is True
    unchanged = client.get(f"/api/corpora/{corpus}/versions", headers=contributor).json()
    assert len(unchanged) == 2, "the proposal leaves the corpus as it was"

    # Direct overwrite stays with the curators: the contributor's direct import is refused,
    # and so is the combination of a proposal with a version of the caller's own.
    direct = client.post(
        lines, params={"mode": "upsert"}, content=LINE, headers={**contributor, **JSON_LINES}
    )
    assert direct.status_code == 403, direct.text
    pinned = client.post(
        lines,
        params={"mode": "upsert", "proposal_title": "x", "expected_version": "0" * 40},
        content=LINE,
        headers={**contributor, **JSON_LINES},
    )
    assert pinned.status_code == 422, pinned.text

    # The curators decide: the contributor may not merge it, the corpus's curator does.
    merge = f"{seen}/merge"
    decision = {"reviewed_head": as_contributor["head"], "reason": "The deacon, as written."}
    assert client.post(merge, json=decision, headers=contributor).status_code == 403
    merged = client.post(merge, json=decision, headers=administrator)
    assert merged.status_code == 200, merged.text
    again = client.post(
        lines,
        params={"mode": "upsert", "proposal_title": "Import letters.jsonl"},
        content=LINE,
        headers={**contributor, **JSON_LINES},
    )
    assert again.json() == {"proposed_change_set_id": None}, "the corpus holds the text now"
    curated = client.post(
        lines,
        params={"mode": "upsert"},
        content=b'{"key": "1/1", "text": "Ortwin Fabelmann, priest.", "metadata": {}}\n',
        headers={**administrator, **JSON_LINES},
    )
    assert (curated.status_code, curated.json()["created_version"]) == (200, True), curated.text

    for refused in (
        client.get(route, headers=reader),
        client.post(
            lines,
            params={"mode": "upsert", "proposal_title": "Import letters.jsonl"},
            content=LINE,
            headers={**reader, **JSON_LINES},
        ),
    ):
        assert refused.status_code == 403, refused.text
        assert refused.json()["details"]["refusal"] == "missing_permission"


def test_nothing_is_imported_into_dmws_own_project(client: TestClient) -> None:
    _, administrator, _ = _people(client)
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    core = client.portal.call(resources.accounts.installation.own_dmw_project, None)

    refused = client.post(
        f"/api/projects/{core}/corpora",
        json={"name": "Fictional register", "segmentation": SEGMENTATION},
        headers=administrator,
    )
    assert refused.status_code == 403, refused.text
    assert refused.json()["details"]["refusal"] == "dmw_core"
