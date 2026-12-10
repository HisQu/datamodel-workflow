"""Spec: an installation that runs the previous release upgrades to this one without anyone's
help (ADR-0037 D1 to D3, docs/deploy.md D-12). The previous release installs the library it
shipped, a fictional project pins it, and that release starts once more; then this release
starts over the same store. Its load ends installed with no seed proposal left waiting, it
publishes this release's library version and moves the project's pin to it (D3 as amended
on 2 Nov: the installation merges the move), and its next start proposes nothing.

The previous release runs as itself (tests/api/previous_release.py). MongoDB; the shipped
library; fictional people and project."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest

from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState
from dmw.kernel.ids import ProjectId
from dmw.seeding.review_reads import WITHOUT_BLOCKS, open_conflicts, review_path
from tests.api.library_extraction import LIBRARY
from tests.api.previous_release import previous_release_configuration, previous_server, running
from tests.api.shipped_library import _change_sets, shipped_load_outcome
from tests.api.test_dmw_library import (
    _installing,
    _latest,
    _log_in_headers,
    _open_offers,
    _pins,
    _wait_for,
)
from tests.content.mongo_support import SETUP_TOKEN, mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.support import unused_local_port

if TYPE_CHECKING:
    from pathlib import Path

    import httpx2
    from fastapi.testclient import TestClient
    from pydantic import JsonValue


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_an_installation_of_the_previous_release_upgrades_to_this_one(tmp_path: Path) -> None:
    server = previous_server(tmp_path / "previous")
    port = unused_local_port()
    store = tmp_path / "store"
    store.mkdir()
    settings = mongo_test_settings(
        store, extra_configuration=previous_release_configuration(server, port)
    )
    previous = partial(running, server, store / "local.toml", port, tmp_path / "previous.log")
    try:
        with previous() as client:
            administrator, project = _administrator_with_project(client)
            library = _installed(client, administrator)
            shipped_before = _latest(client, administrator, library)
            _wait_for(partial(_pins, client, administrator, project))
            assert _pins(client, administrator, project) == {library: shipped_before}
        with previous() as client:
            assert _installed(client, _log_in_headers(client)) == library

        with _installing(settings, store, LIBRARY) as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            shipped = _latest(client, headers, library)
            assert shipped != shipped_before, "this release ships another library version"
            assert _change_sets(client, headers, library, "open") == []
            _wait_for(partial(_pinned_at, client, headers, project, {library: shipped}))
            assert _open_offers(client, headers, project) == []
            for moved in (library, project):  # to the process ontology it ships (V21)
                assert _process_ontology(client, moved) in {None, UpgradeState.CURRENT}
            merged = {
                project_id: _change_sets(client, headers, project_id, "merged")
                for project_id in (library, project)
            }

        with _installing(settings, store, LIBRARY) as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            assert _latest(client, headers, library) == shipped
            for project_id, before in merged.items():
                assert _change_sets(client, headers, project_id, "merged") == before
                assert _change_sets(client, headers, project_id, "open") == []
    finally:
        release_test_database(settings)


def _administrator_with_project(client: httpx2.Client) -> tuple[dict[str, str], str]:
    """The first administrator, signed in, and a project they made, which starts with the
    DMW library as a new project does."""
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
    headers = _log_in_headers(client)
    project = client.post("/api/projects", json={"name": "Fictional letters"}, headers=headers)
    assert project.status_code == 201, project.text
    return headers, str(project.json()["id"])


def _installed(client: httpx2.Client, headers: dict[str, str]) -> str:
    """The library this start installed, once its load has ended; a failed load names its
    reason and each seed proposal it left open, with that proposal's conflicts."""
    outcome = shipped_load_outcome(client, headers)
    if outcome["state"] != "installed":
        library = next(
            str(project["id"])
            for project in client.get("/api/projects", headers=headers).json()
            if project["installation_owned"]
        )
        left = {
            change_set: _conflicts(client, headers, change_set)
            for change_set in _change_sets(client, headers, library, "open")
        }
        pytest.fail(f"The DMW library failed: {outcome['reason']}\nOpen, with conflicts: {left}")
    return str(outcome["project_id"])


def _conflicts(client: httpx2.Client, headers: dict[str, str], change_set: str) -> object:
    review = client.get(f"/api{review_path(change_set)}", params=WITHOUT_BLOCKS, headers=headers)
    assert review.status_code == 200, review.text
    body: JsonValue = review.json()
    found = open_conflicts(body)
    return None if found is None else sorted(found)


def _pinned_at(
    client: httpx2.Client, headers: dict[str, str], project: str, pins: dict[str, str]
) -> bool | None:
    """True once the project pins `pins`: the reconciliation runs after publication."""
    return True if _pins(client, headers, project) == pins else None


def _process_ontology(client: TestClient, project_id: str) -> UpgradeState | None:
    """Where the project stands towards the DMW process ontology this release ships."""
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    found = client.portal.call(
        resources.content.process_ontology.preflight, ProjectId.parse(project_id)
    )
    return None if found is None else found.state
