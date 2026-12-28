"""A world for `just sandbox walk`: a curator who is asked to review change sets whose Runs they
may not read (ADR-0031 D4, accounts.md "See others' Runs"), with a scripted agent and no LLM.

Four Runs of "Improve the ontology" in the DMW process ontology project, hosted by Ada, wait in
their review step. Rita Lesefeld ("reader") curates the project's ontology modules, so each review
waits for her too, but its Contributors, her other group, do not see others' Runs:

- `en-address`, `en-row`, `de-address`, `de-row`: the four reviews' addresses, `/reviews/<id>`;
- `run`: one of the Runs, which Rita can't open;
- `runs`: the project's Runs, whose sidebar lists the reviews that wait for her.

    python -m tests.e2e.unread_run_review_world --sandbox-stage

Fictional people and texts only.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.accounts import ProjectRole, SystemGroup
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.project_groups import curate_kind
from tests.api.run_members import switch_off
from tests.api.threads_setup import EMAIL, PASSWORD, build_api_world, connected_connector
from tests.e2e.acceptance_demo import Demo
from tests.e2e.dmw_process_ontology_rehearsal_world import (
    DEVELOPMENT_SEED,
    IMPROVE_ONTOLOGY_WORKFLOW_ID,
    PROJECT_NAME,
)
from tests.e2e.review_send_back_world import started, to_review
from tests.e2e.sandbox_cast import RITA
from tests.e2e.sandbox_seed import (
    Membership,
    Seed,
    administrator,
    approved_member,
    staged_in_process,
)
from tests.seeding.in_process import TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

ASKED: Final = {
    "en-address": "Scope notes, first round",
    "en-row": "Scope notes, second round",
    "de-address": "Scope notes, third round",
    "de-row": "Scope notes, fourth round",
}
"""Each review by its page's name, with its title."""


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(EMAIL, PASSWORD)
    api.wait_for_dmw_library()
    project = seed_processes(
        api, read_process_seed(DEVELOPMENT_SEED), project_name=PROJECT_NAME, user=user
    ).project_id
    demo = Demo(world, api, project, corpus_version="", entry="")
    workflow = demo.reference(IMPROVE_ONTOLOGY_WORKFLOW_ID)
    pages = {"runs": f"/p/{project}/threads"}
    with connected_connector(world) as connector:
        for page, title in ASKED.items():
            thread = started(demo, workflow, f"{page}: scope notes")
            change_set, _ = to_review(demo, connector, thread, title)
            pages |= {page: f"/reviews/{change_set}", "run": f"/threads/{thread}"}
    rita = approved_member(api, RITA, Membership(project, ProjectRole.CONTRIBUTOR))
    curate_kind(client, world.headers, project, rita.user_id, "ontology_module")
    switch_off(replace(world, project_id=project), SystemGroup.CONTRIBUTORS, "view", "propose")
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada, "reader": rita}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, dmw_library=True))
