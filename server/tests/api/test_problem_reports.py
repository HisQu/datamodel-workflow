"""'Report a problem' files an issue on the installation's DMW project (F13, W-08): a person who
may not open that project reports, on the DMW version the server runs, and the account
administrators read it there, with the reporter's name (W-08c). Fictional people and text only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api import application
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from tests.api.test_dmw_library import (
    _dmw_project,
    _installing,
    _latest,
    _log_in_headers,
    _pins,
    _wait_for,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _assert_problem, _project_with_reader
from tests.support import at

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_anyone_signed_in_reports_a_problem_and_the_administrators_read_it(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with _installing(settings, tmp_path) as client:
            first, administrator, _, member = _project_with_reader(client)
            _wait_for(partial(_pins, client, administrator, first))
            library = _dmw_project(client, administrator)
            assert library is not None
            dmw = str(library["id"])
            # The member may not open the DMW project, and still reports.
            assert client.get(f"/api/projects/{dmw}/issues", headers=member).status_code == 403
            # A description over the comment limit is refused and leaves no issue behind.
            too_long = client.post(
                "/api/problem-reports",
                json={
                    "title": "Too long",
                    "body": "x" * (settings.content.maximum_comment_characters + 1),
                },
                headers=member,
            )
            assert too_long.status_code == 422, too_long.text
            reported = client.post(
                "/api/problem-reports",
                json={"title": "Start stays grey", "body": "Reference fictional-request-1."},
                headers=member,
            )
            assert reported.status_code == 201, reported.text
            issue = reported.json()
            assert issue["subject_kind"] == "collection_version"
            assert issue["subject"] == _latest(client, administrator, dmw)

            listed = client.get(f"/api/projects/{dmw}/issues", headers=administrator)
            assert listed.status_code == 200, listed.text
            assert [item["title"] for item in listed.json()] == ["Start stays grey"]
            # The administrator reads who reported it, though the reporter is no member (W-08c).
            discussion = client.get(
                f"/api/projects/{dmw}/discussion",
                params={"subject_kind": issue["subject_kind"], "subject": issue["subject"]},
                headers=administrator,
            )
            assert discussion.status_code == 200, discussion.text
            assert discussion.json()["names"][issue["opened_by"]] == "Bo Fictional"
            unsigned = client.post("/api/problem-reports", json={"title": "Anonymous"})
            assert unsigned.status_code == 401
    finally:
        release_test_database(settings)


def test_a_restart_knows_its_dmw_project_before_the_library_has_reloaded(tmp_path: Path) -> None:
    """Which project is DMW's own is a fact of the installation, not of a start's load: from
    the first request after a restart, while the library still reloads, a problem report goes
    to the DMW project and the projects list shows each project's DMW basis. Only the load's
    own state says it still loads (ADR-0037)."""
    settings = mongo_test_settings(tmp_path)
    try:
        with _installing(settings, tmp_path) as client:
            first, administrator, _, _ = _project_with_reader(client)
            pinned = _wait_for(partial(_pins, client, administrator, first))
            dmw = str(_wait_for(partial(_dmw_project, client, administrator))["id"])

        # A start whose load never ends stands in for every start's reload.
        with TestClient(application.create_app(settings)) as client:
            administrator = _log_in_headers(client)
            loading = client.get("/api/dmw-library", headers=administrator)
            assert loading.json() == {"project_id": None, "state": "loading", "reason": None}

            reported = client.post(
                "/api/problem-reports",
                json={"title": "Fictional report", "body": "Reported during a reload."},
                headers=administrator,
            )
            assert reported.status_code == 201, reported.text
            assert reported.json()["subject"] == _latest(client, administrator, dmw)
            listed = {
                project["id"]: project
                for project in client.get("/api/projects", headers=administrator).json()
            }
            assert listed[dmw]["basis"] is None
            assert listed[first]["basis"]["library_version"] == at(pinned, dmw)
    finally:
        release_test_database(settings)


def test_a_new_installation_takes_reports_once_its_dmw_project_has_started(
    tmp_path: Path,
) -> None:
    """A report names the DMW version the server runs. A new installation's first start makes
    its DMW project before it loads the library into it; until that load has started it, a
    report is refused as not yet possible, never filed on a half-loaded version."""
    settings = mongo_test_settings(tmp_path)
    try:
        # A start whose load never ends: the project is made, the library never loaded.
        with TestClient(application.create_app(settings)) as client:
            _, administrator, _, _ = _project_with_reader(client)
            resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
            assert isinstance(resources, ApplicationResources)
            assert client.portal is not None
            client.portal.call(resources.accounts.installation.own_dmw_project, None)

            refused = client.post(
                "/api/problem-reports",
                json={"title": "Fictional early report", "body": "Reported while installing."},
                headers=administrator,
            )
            _assert_problem(refused, 503, "dependency_unavailable")
    finally:
        release_test_database(settings)
