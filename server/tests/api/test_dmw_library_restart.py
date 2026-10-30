"""Spec: every start loads the shipped DMW library (ADR-0037 D1), and over its own installed
state that load changes nothing: it proposes no change set, so none waits refused, and the
library is published again. MongoDB; the shipped library and a fictional administrator."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest

from dmw.api import dmw_library
from dmw.entry_point import InProcessDmwLibrary
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.seeding import DmwApiClient, SeedingFailedError
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP, ShippedLibraryStarts
from tests.api.test_dmw_library import _installing, _wait_for
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    _project_with_reader,
)
from tests.seeding.in_process import TestClientTransport

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.mongo_integration
@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_a_restart_reloads_the_library_over_its_own_state_without_a_change_set(
    shipped_library_starts: ShippedLibraryStarts,
) -> None:
    # Its RDF items are compared as written and stored canonically; the server finds that
    # they change nothing (content.md, As built: a proposal that changes nothing).
    first, second = shipped_library_starts.first, shipped_library_starts.second
    assert second.library == first.library
    assert second.open_change_sets == []
    assert second.merged_change_sets == first.merged_change_sets


@pytest.mark.mongo_integration
@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (
            DmwError(ErrorCode.PERMISSION_DENIED, "The library needs a curator's review."),
            "The library needs a curator's review.",
        ),
        (
            RuntimeError("fictional internal diagnostic"),
            "The DMW library could not be installed. See the server log for details.",
        ),
    ],
)
def test_a_refused_load_reports_its_reason_and_the_seed_stops_without_waiting(
    tmp_path: Path, error: Exception, reason: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Spec PI-2: a failed load exposes its safe reason; a seed fails without polling."""
    settings = mongo_test_settings(tmp_path)
    try:
        with (
            patch.object(InProcessDmwLibrary, "load", side_effect=error),
            _installing(settings, tmp_path) as client,
        ):
            _, administrator, _, _ = _project_with_reader(client)
            _wait_for(lambda: "The DMW library could not be installed" in caplog.text or None)
            response = client.get("/api/dmw-library", headers=administrator)
            assert response.status_code == 200, response.text
            assert response.json() == {"state": "failed", "reason": reason, "project_id": None}
            api = DmwApiClient(TestClientTransport(client))
            api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            with (
                patch("dmw.seeding.api_client.time.sleep", side_effect=AssertionError("slept")),
                pytest.raises(SeedingFailedError, match=reason),
            ):
                api.wait_for_dmw_library(seconds=0)
    finally:
        release_test_database(settings)


@pytest.mark.mongo_integration
@pytest.mark.parametrize("reconciliation", ["upgrade_every_project", "keep_every_project_pinning"])
def test_publication_stays_installed_when_reconciliation_fails(
    tmp_path: Path, reconciliation: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Spec Q1: after publication, a reconciliation error is logged; installed is terminal."""
    settings = mongo_test_settings(tmp_path)
    try:
        with (
            patch.object(dmw_library, reconciliation, new=AsyncMock(side_effect=RuntimeError)),
            _installing(settings, tmp_path) as client,
        ):
            _, administrator, _, _ = _project_with_reader(client)
            _wait_for(lambda: "The DMW library could not be installed" in caplog.text or None)
            response = client.get("/api/dmw-library", headers=administrator)
            assert response.status_code == 200, response.text
            outcome = response.json()
            assert outcome["state"] == "installed"
            assert outcome["reason"] is None
            assert outcome["project_id"] is not None
            content = client.get(
                f"/api/projects/{outcome['project_id']}/content", headers=administrator
            )
            assert content.status_code == 200, content.text
    finally:
        release_test_database(settings)
