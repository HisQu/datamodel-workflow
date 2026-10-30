"""Spec: every start loads the shipped DMW library (ADR-0037 D1), and over its own installed
state that load changes nothing: it proposes no change set, so none waits refused, and the
library is published again. MongoDB; the shipped library and a fictional administrator."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.api.test_dmw_library import _installing, _log_in_headers, _wait_for
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

_SHIPPED_LIBRARY: Final = Path(__file__).resolve().parents[2] / "seed" / "library"
_SHIPPED_INSTALLED_WITHIN_SECONDS: Final = 300.0
"""The shipped library replays its history at its first start."""


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_a_restart_reloads_the_library_over_its_own_state_without_a_change_set(
    tmp_path: Path,
) -> None:
    # Its RDF items are compared as written and stored canonically; the server finds that
    # they change nothing (content.md, As built: a proposal that changes nothing).
    settings = mongo_test_settings(tmp_path)
    published = partial(_wait_for, within=_SHIPPED_INSTALLED_WITHIN_SECONDS)
    try:
        with _installing(settings, tmp_path, _SHIPPED_LIBRARY) as client:
            _, administrator, _, _ = _project_with_reader(client)
            library = published(partial(_published_library, client, administrator))
            merged = _change_sets(client, administrator, library, "merged")

        with _installing(settings, tmp_path, _SHIPPED_LIBRARY) as client:
            administrator = _log_in_headers(client)
            assert published(partial(_published_library, client, administrator)) == library
            assert _change_sets(client, administrator, library, "open") == []
            assert _change_sets(client, administrator, library, "merged") == merged
    finally:
        release_test_database(settings)


def _published_library(client: TestClient, headers: dict[str, str]) -> str | None:
    """The DMW library this start published, once its load has finished."""
    installed = client.get("/api/dmw-library", headers=headers).json()
    project_id = at(installed, "project_id")
    return None if project_id is None else str(project_id)


def _change_sets(
    client: TestClient, headers: dict[str, str], project_id: str, state: str
) -> list[str]:
    listed = client.get(
        f"/api/projects/{project_id}/content/change-sets",
        params={"state": state},
        headers=headers,
    )
    assert listed.status_code == 200, listed.text
    return [str(entry["change_set_id"]) for entry in listed.json()]
