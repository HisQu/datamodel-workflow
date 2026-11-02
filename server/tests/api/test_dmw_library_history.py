"""Spec: a fresh install builds every DMW library version a release shipped, so a saved run
recorded on an installation of an earlier release imports into a project of a fresh one
(PG-5, ADR-0037 D1; the library README's `history/`). From 28 Oct, `items/` held the prompt
"Draft competency questions" at a version no later release ships. A Thread started with it as
its agent instructions, exported as an installation of that release would export it, imports
on a fresh install of today's release. MongoDB; the shipped library; fictional people."""

from __future__ import annotations

import json
from functools import partial
from typing import Final

import pytest

from dmw.content.public.project import read_item_file
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from dmw.seeding.process_seed import git_blob_id
from dmw.seeding.saved_runs import export_saved_run
from tests.api.library_extraction import LIBRARY
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP, ShippedLibraryWorld
from tests.api.test_dmw_library import _latest, _log_in_headers, _pins, _wait_for
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.seeding.in_process import TestClientTransport

PROMPT: Final = LIBRARY / "items" / "prompts" / "draft-competency-questions.md"
EARLIER_PROMPT: Final = (
    "01a15806-d722-75c5-a78e-28ab6e4cccd7@4d64c389194a603cefca95e03d1d0654f0922658"
)
"""The prompt as `items/` held it from 28 Oct (commit 96176f12f), a version no later release's
`items/` holds."""


@pytest.mark.mongo_integration
@pytest.mark.library_install
@pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)
def test_a_run_recorded_on_an_earlier_release_imports_on_a_fresh_install(
    shipped_library_world: ShippedLibraryWorld,
) -> None:
    client = shipped_library_world.client
    headers = _log_in_headers(client)
    created = client.post("/api/projects", json={"name": "Fictional history"}, headers=headers)
    assert created.status_code == 201, created.text
    project = str(created.json()["id"])
    _wait_for(partial(_pins, client, headers, project))
    prompt = PROMPT.read_bytes()
    current = f"{read_item_file(prompt).item_id}@{git_blob_id(prompt)}"
    assert current != EARLIER_PROMPT
    started = client.post(
        f"/api/projects/{project}/threads",
        json={
            "title": "Fictional instructions",
            "workflow": None,
            "bindings": {
                "content_version": _latest(client, headers, project),
                "corpus_version": None,
                "subject": None,
            },
            "settings": {
                "route": None,
                "step_routes": {},
                "permission_profile": "dmw_tools_only",
                "reply_tools": {"dmw": [], "skill_servers": [], "agent_skills": []},
                "reply_item_kinds": [],
                "agent_instructions": current,
                "history_preamble": "full_history@1",
            },
            "client_request_id": "history-start",
        },
        headers=headers,
    )
    assert started.status_code == 201, started.text
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
    run = export_saved_run(api, str(started.json()["thread_id"]))
    # As an installation of the 28 Oct release recorded it: its library held that version.
    recorded = compact_json_text(run.thread)
    assert current in recorded
    recording = json.loads(recorded.replace(current, EARLIER_PROMPT))

    imported = client.post(
        f"/api/projects/{project}/threads/imports",
        json={
            "recording": recording,
            "provenance": run.provenance.model_dump(mode="json"),
            "content_version": _latest(client, headers, project),
            "corpus_version": None,
            "documents": {},
            "change_sets": {},
        },
        headers=headers,
    )

    assert imported.status_code == 201, imported.text
