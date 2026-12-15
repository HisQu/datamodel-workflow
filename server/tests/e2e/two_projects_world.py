"""Two projects for `just sandbox walk` (Q-37, the project is part of the address): walks open
both side by side in two tabs, and follow addresses saved before the project was part of them.

    python -m tests.e2e.two_projects_world --sandbox-stage

Stages, through every real module, with no LLM: "Fictional project" (`build_api_world`) with its
data model, one document and a saved Run, "Second fictional project" with a document of its
own, and "Closed fictional project". Ada Fictional administers all three; Konrad Quellenfeld
contributes to the first two and can't open the third. The pages are the places as addresses
named them before Q-37 (`/threads/…`, `/documents/…`), each project's own address, and the first
project's things under the second project's address. Fictional people and texts only.
"""

from __future__ import annotations

import statistics
import sys
import time
from typing import TYPE_CHECKING
from urllib.parse import quote

from dmw.accounts import ProjectRole
from dmw.accounts.domain.permission_sets import STARTER_GROUP_OF_ROLE
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.project_groups import starter_group_in
from tests.api.routes.data.test_instance_data_routes import MODEL
from tests.api.threads_setup import ENTRY, SEGMENTATION, _ok, build_api_world, publish_workflow
from tests.e2e.sandbox_cast import KONRAD
from tests.e2e.sandbox_seed import (
    Account,
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each, facts_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from tests.api.threads_setup import ApiWorld


def _segment(text: str) -> str:
    """One address segment, as the web app's `encodePathSegment` writes it: a version's `@`
    stays."""
    return quote(text, safe="@")


def _second_project(world: ApiWorld) -> tuple[str, str]:
    """A second project of the administrator's, with one document: its ID and the document."""
    client, headers = world.client, world.headers
    project = _ok(
        client.post("/api/projects", json={"name": "Second fictional project"}, headers=headers),
        201,
    )
    project_id = str(project["id"])
    corpus = _ok(
        client.post(
            f"/api/projects/{project_id}/corpora",
            json={"name": "Second fictional register", "segmentation": SEGMENTATION},
            headers=headers,
        ),
        201,
    )
    imported = _ok(
        client.post(
            f"/api/corpora/{corpus['corpus_id']}/imports",
            json={
                "mode": "upsert",
                "expected_version": None,
                "segmentation": None,
                "documents": [{"key": "2/1", "text": ENTRY, "metadata": {}}],
            },
            headers=headers,
        )
    )
    commit = str(imported["version"]).split("@")[1]
    listing = _ok(
        client.get(
            f"/api/corpora/{corpus['corpus_id']}/versions/{commit}/documents", headers=headers
        )
    )
    (document,) = (str(at(item, "reference")) for item in each(listing, "documents"))
    return project_id, document


def _timed_item_projects(client: TestClient, reader: Account, item: str) -> str:
    """The projects that show `item` to the walk's account, and how long their read takes on
    this stack (Q-37 cut 2: one pin check per other project the account may read)."""
    api = signed_in(DmwApiClient(TestClientTransport(client)), reader)
    timings: list[float] = []
    projects: object = None
    for _ in range(5):
        started = time.perf_counter()
        projects = api.json("GET", f"/content/items/{_segment(item)}/projects")
        timings.append(time.perf_counter() - started)
    client.cookies.clear()
    return f"{projects} in {statistics.median(timings) * 1000:.0f} ms, the median of 5 reads"


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=MODEL)
    ada = administrator(world)
    admin = signed_in(DmwApiClient(TestClientTransport(client)), ada)
    konrad = approved_member(admin, KONRAD, Membership(world.project_id, ProjectRole.CONTRIBUTOR))
    # Accepting an invitation may leave its session in the test client's jar; the stage goes on
    # as the administrator, by her bearer token alone.
    client.cookies.clear()
    second, second_document = _second_project(world)
    contributors = starter_group_in(
        admin.json("GET", f"/projects/{second}/access"),
        STARTER_GROUP_OF_ROLE[ProjectRole.CONTRIBUTOR],
    )
    admin.json(
        "POST", f"/accounts/groups/{contributors}/members", json_body={"user_id": konrad.user_id}
    )
    closed = _ok(
        world.client.post(
            "/api/projects", json={"name": "Closed fictional project"}, headers=world.headers
        ),
        201,
    )
    bindings = at(facts_of(world.thread_body), "bindings")
    document = str(at(bindings, "subject"))
    commit = str(at(bindings, "content_version")).split("@")[1]
    term = f"{FICTIONAL_NAMESPACE}Person"
    # An item of the first project: a Workflow published for the walk.
    item, _ = publish_workflow(world.client, world.headers, world.project_id)
    run_place = f"/threads/{_segment(world.thread_id)}#1"
    document_place = f"/documents/{_segment(document)}"
    term_place = f"/data-model/{_segment(commit)}/terms/{_segment(term)}"
    item_place = f"/items/{_segment(item)}"
    in_second = f"/p/{_segment(second)}"
    pages = {
        "first": f"/p/{_segment(world.project_id)}/documents",
        "second": f"{in_second}/threads",
        "old-run-entry": run_place,
        "old-document": document_place,
        "old-second-document": f"/documents/{_segment(second_document)}",
        "old-term": term_place,
        "old-item": item_place,
        "old-section": "/workflows",
        "run-under-second": f"{in_second}{run_place}",
        "document-under-second": f"{in_second}{document_place}",
        "term-under-second": f"{in_second}{term_place}",
        "item-under-second": f"{in_second}{item_place}",
        "closed": f"/p/{_segment(str(closed['id']))}/documents",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the places
    print(f"Item projects for the walk's account: {_timed_item_projects(client, konrad, item)}")  # noqa: T201
    return Seed({"administrator": ada, "contributor": konrad}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
