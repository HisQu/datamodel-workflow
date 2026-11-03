"""Which deploy this server runs (F160): the commit the deploy archive recorded, and when this
server started, for signed-in people only. Fictional people only."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.api.routes.server_build import deployed_commit
from dmw.kernel.json_forms import readable_json_text
from tests.content.mongo_support import SETUP_TOKEN, mongo_test_settings, release_test_database

if TYPE_CHECKING:
    from pathlib import Path

COMMIT: Final = "92a99090d6fe8a030366adf85d74b55561927b7c"
EMAIL: Final = "ada.fictional@example.invalid"
PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional


# Spec: F160 (decisions-frontend.md, decided 3 Nov 12:52; the orchestrator's option (a), 17:21):
# the help menu names the deployed commit, from `build.json`, which `just deploy-archive` writes.
# A server run from a checkout has none and names none; nothing else in the file is believed.
def test_only_the_commit_the_deploy_archive_writes_is_believed(tmp_path: Path) -> None:
    build_file = tmp_path / "build.json"
    assert deployed_commit(build_file) is None
    build_file.write_text(readable_json_text({"commit": COMMIT}), encoding="utf-8")
    assert deployed_commit(build_file) == COMMIT
    for written in ('{"commit": "92a9909"}', '{"commit": 7}', '["commit"]', "not json"):
        build_file.write_text(written, encoding="utf-8")
        assert deployed_commit(build_file) is None, written


@pytest.mark.mongo_integration
def test_a_signed_in_person_reads_the_build_and_nobody_else(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with TestClient(create_app(settings)) as client:
            anonymous = client.get("/api/server/build")
            created = client.post(
                "/api/accounts/first-administrator",
                json={
                    "setup_token": SETUP_TOKEN,
                    "email": EMAIL,
                    "password": PASSWORD,
                    "display_name": "Ada Fictional",
                },
            )
            assert created.status_code == 201, created.text
            session = client.post(
                "/api/accounts/sessions",
                json={"email": EMAIL, "password": PASSWORD, "transport": "bearer"},
            )
            bearer = {"Authorization": f"Bearer {session.json()['session_token']}"}
            build = client.get("/api/server/build", headers=bearer)
    finally:
        release_test_database(settings)
    assert anonymous.status_code == 401
    assert build.status_code == 200, build.text
    # The tests run from a checkout, so no deploy is named; the start time always is.
    assert build.json()["commit"] is None
    assert datetime.fromisoformat(build.json()["started_at"]).tzinfo is not None
