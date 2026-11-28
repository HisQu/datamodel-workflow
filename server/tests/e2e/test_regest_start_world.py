"""The world of the usable-Run-inputs walk (tests/e2e/regest_start_world.py): a Run on one regest
and its head reads both, and the focus its host picked holds through a failed attempt (#104,
#230). Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.threads_setup import SERVER_ORIGIN, _ok
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.e2e.regest_start_world import FIRST_FOCUS, staged_runs

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration


def test_a_run_on_a_regest_and_its_head_reads_both_and_keeps_its_focus(tmp_path: Path) -> None:
    """Spec: #104: a Run started on the second regest with its head reads the head and that
    regest, not the first one; #230: the step's prompt reads the focus its host picked."""
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            world, _, thread_id = staged_runs(client)
            parts = _ok(
                client.post(
                    f"/api/threads/{thread_id}/prompt-parts",
                    json={"step_key": "annotate"},
                    headers=world.headers,
                )
            )
            prompt = str(parts["prompt"])
            assert "## Entry 1" in prompt, prompt
            assert "## Entry 2" in prompt, prompt
            assert "Ortwin Fabelmann" in prompt, prompt
            assert "Pays 30 fictional florins" in prompt, prompt
            assert "Asks for a benefice" not in prompt, prompt
            assert f"Mark the {FIRST_FOCUS} only." in prompt, prompt
    finally:
        release_test_database(settings)
