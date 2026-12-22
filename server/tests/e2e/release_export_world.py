"""A checked release and a Run whose recording as knowledge data failed, for the walk of the
release page's publishing lines and the problem card's "Record again" (UI/UX rows C-B9 and
C-B23; knowledge-data.md K-2, K-13; PRV-181). Staged for `just sandbox walk`.

    python -m tests.e2e.release_export_world --sandbox-stage

A fake connector annotates the fictional entry twice. The first Run's result is recorded,
accepted in its acceptance step and released as version 1. The second Run annotates while
module D refuses every recording, so module C's real handoff writes the problem entry a
failed recording leaves; D is whole again before the sandbox's server starts. The sandbox has
no ResearchSpace. Fictional people, texts and terms only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final
from unittest.mock import patch

from dmw.api.resources import ApplicationResources
from dmw.kernel.errors import DmwError, ErrorCode
from tests.api.project_groups import curate_kind
from tests.api.routes.data.acceptance import add_acceptance_workflow, decide_in_review
from tests.api.routes.data.knowledge_world import annotated, ok
from tests.api.threads_setup import build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, each, facts_of, workflow_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.data import ExtractionFacts, RecordedExtraction
    from tests.api.threads_setup import ApiWorld

METADATA: Final = {
    "title": "Fictional register people",
    "licence": "CC-BY-4.0",
    "description": "People named in the fictional register's entries.",
}


def _released(world: ApiWorld, curator: str) -> str:
    """The first Run's result, accepted and released as version 1: the release series' ID."""
    client = world.client
    annotated(world)
    listed = ok(
        client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    source = str(at(listed, "items", 0, "source"))
    curate_kind(client, world.headers, world.project_id, curator, "label_list")
    add_acceptance_workflow(client, world.headers, world.project_id, curator)
    decide_in_review(client, world.headers, source)
    release = ok(
        client.post(
            f"/api/projects/{world.project_id}/releases",
            headers=world.headers,
            json={"metadata": METADATA, "members": [source], "expected_latest_version": 0},
        ),
        201,
    )
    assert at(release, "version", "checks_status") == "pass", release
    return str(at(release, "dataset_id"))


def _failed_recording(world: ApiWorld, resources: ApplicationResources) -> str:
    """A second Run annotated while D refuses every recording: its ID."""
    facts = facts_of(world.thread_body)
    started = {
        "title": "Annotate the fictional entry again",
        "workflow": workflow_of(world.thread_body),
        "bindings": facts["bindings"],
        "settings": facts["settings"],
        "client_request_id": "release-export-second-run",
    }
    world.thread_body = ok(
        world.client.post(
            f"/api/projects/{world.project_id}/threads", headers=world.headers, json=started
        ),
        201,
    )

    async def refusing(_self: object, _facts: ExtractionFacts) -> RecordedExtraction:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional store is away.")

    with patch.object(type(resources.knowledge.extractions), "record", refusing):
        annotated(world)
    unrecorded = ok(
        world.client.get(
            f"/api/threads/{world.thread_id}/knowledge-data/unrecorded", headers=world.headers
        )
    )
    assert len(each(unrecorded, "items")) == 1, unrecorded
    return world.thread_id


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    dataset = _released(world, ada.user_id)
    run = _failed_recording(world, resources)
    pages = {"release": f"/data-model/releases/{dataset}#version-1", "run": f"/threads/{run}"}
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
