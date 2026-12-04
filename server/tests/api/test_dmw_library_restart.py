"""Spec: every start loads the shipped DMW library (ADR-0037 D1), and over its own installed
state that load changes nothing: it proposes no change set, so none waits refused, and the
library is published again. MongoDB; the shipped library and a fictional administrator."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock, patch

import pytest

from dmw.api import dmw_library
from dmw.entry_point import InProcessDmwLibrary
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import DmwApiClient, SeedingFailedError
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP, ShippedLibraryStarts
from tests.api.test_dmw_library import _installing, _library_seed, _wait_for
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    _project_with_reader,
)
from tests.seeding.clock import seed_clock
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
def test_a_shipped_load_refused_by_checks_publishes_the_curator_refusal(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Spec PI-2/R1-S1: a real shipped-load refusal reaches the route with its reason."""
    seed = _library_seed(tmp_path)
    questions = seed / "items" / "competency-questions"
    questions.mkdir()
    question_id = "019a0000-0000-7000-8000-0000000000d1"
    (questions / "refused.json").write_bytes(
        readable_json_bytes(
            {
                "format": "dmw-competency-question/1",
                "item_id": question_id,
                "question": "Does the fictional load pass its check?",
                "sparql": "ASK {}\n",
                "expected_result": {"kind": "boolean", "value": False},
                "example_answer": "False.",
                "inference": "none",
                "tags": [],
            }
        )
    )
    settings = mongo_test_settings(tmp_path)
    try:
        with _installing(settings, tmp_path, seed) as client:
            _, administrator, _, _ = _project_with_reader(client)
            _wait_for(lambda: "The DMW library could not be installed" in caplog.text or None)
            outcome = client.get("/api/dmw-library", headers=administrator).json()
            assert outcome["state"] == "failed"
            assert outcome["project_id"] is None
            assert "needs a curator's look before merging: failing checks [" in outcome["reason"]
            assert question_id in outcome["reason"]
            api = DmwApiClient(TestClientTransport(client))
            api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            library = next(project for project in api.projects() if project.installation_owned)
            (refused,) = api.change_sets(library.id, state="open")
            findings = api.review(refused.change_set_id).open_findings
            assert any(check.startswith(question_id) for check in findings.failing_check_ids)
            assert refused.change_set_id in outcome["reason"]
            with pytest.raises(SeedingFailedError, match="needs a curator's look"):
                api.wait_for_dmw_library(seconds=0)
    finally:
        release_test_database(settings)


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
                seed_clock(sleep=Mock(side_effect=AssertionError("slept"))),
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
