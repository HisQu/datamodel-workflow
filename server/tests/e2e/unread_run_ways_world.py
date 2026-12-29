"""A world for `just sandbox walk`: a contributor whose own things came out of Runs she may not
open (accounts.md, "See others' Runs"), with no LLM.

Rita Lesefeld ("reader") contributes to two projects, whose Contributors do not see others' Runs:

- "Fictional project", where a Run of Ada's (`run`) recorded a `result`, accepted and then
  carried forward: `revised`, the same address with `?revision=1`;
- "Letters of Sonstwo", whose corpus "Letters" has no upload source yet, so whoever uploads
  first hosts its imports: `import` is its Documents → Import. `ada-edit` and `rita-edit` prepare
  an edit by hand of two DMW library items there.

    python -m tests.e2e.unread_run_ways_world --sandbox-stage

Fictional people and texts only.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.accounts import ProjectRole, SystemGroup
from dmw.api.resources import ApplicationResources
from dmw.data import (
    CarriedAnchor,
    CarriedForwardGeneration,
    CurationDecisionKind,
    ResultKey,
    evidence_spans,
)
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import SegmentRef
from dmw.seeding import DmwApiClient
from tests.api.project_groups import join_project_group
from tests.api.run_members import switch_off
from tests.api.threads_setup import EMAIL, PASSWORD, SEGMENTATION, build_api_world
from tests.e2e.hand_authoring_world import LIBRARY_TOOL, _edit_by_hand, _library_item
from tests.e2e.reading_round_world import MODEL, ORTWIN, ORTWIN_FIRST, _documents, _record
from tests.e2e.sandbox_cast import RITA
from tests.e2e.sandbox_seed import (
    Account,
    Membership,
    Seed,
    administrator,
    approved_member,
    staged_in_process,
    text_at,
)
from tests.seeding.in_process import TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from tests.api.threads_setup import ApiWorld


def _results(client: TestClient, world: ApiWorld, ada: Account) -> dict[str, str]:
    """A result of Ada's Run, accepted, and its revision 1, carried onto the same passages."""
    corpus_version, documents = _documents(world)
    result = _record(
        client,
        world,
        corpus_version=corpus_version,
        document=documents["ortwin"],
        said=ORTWIN_FIRST,
        entry=7,
        run=world.thread_body,
    )
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    extractions = resources.knowledge.extractions
    accept = CurationDecisionKind.ACCEPT

    async def carry() -> None:
        key = ResultKey.parse(result)
        curator = UserId.parse(ada.user_id)
        await extractions.decide(key, kind=accept, comment="Fictional.", curator=curator)
        spans = evidence_spans((await extractions.view(key)).facts)
        anchors = {
            index: CarriedAnchor(SegmentRef.parse(span.segment), span.start, span.end)
            for index, span in enumerate(spans)
        }
        generation = CarriedForwardGeneration(
            revises=result,
            change_set_id=str(ChangeSetId.generate()),
            impact="moved",
            curator=ada.user_id,
            at=datetime.now(UTC),
            note="Fictional: carried onto the entry's new version.",
        )
        await extractions.carry_forward(result, anchors, generation)

    assert client.portal is not None
    client.portal.call(carry)
    page = f"/data-model/instances/{result.replace('#', '/')}"
    run = f"/threads/{world.thread_id}"
    return {"result": page, "revised": f"{page}?revision=1", "run": run}


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client, model=(MODEL,), entry=ORTWIN)
    ada = administrator(world)
    pages = _results(client, world, ada)
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(EMAIL, PASSWORD)
    rita = approved_member(api, RITA, Membership(world.project_id, ProjectRole.CONTRIBUTOR))
    api.wait_for_dmw_library()
    letters = text_at(api.json("POST", "/projects", json_body={"name": "Letters of Sonstwo"}), "id")
    api.json(
        "POST",
        f"/projects/{letters}/corpora",
        json_body={"name": "Letters", "segmentation": SEGMENTATION},
    )
    group = SystemGroup.CONTRIBUTORS
    join_project_group(client, world.headers, letters, group, rita.user_id)
    for project in (world.project_id, letters):
        switch_off(replace(world, project_id=project), group, "view", "propose")
    tool = _library_item(api, letters, "tool", LIBRARY_TOOL)
    step = _library_item(api, letters, "step", None)
    pages |= {
        "import": f"/p/{letters}/documents/import",
        "ada-edit": _edit_by_hand(letters, tool, "tool", "unread-run-ways-ada"),
        "rita-edit": _edit_by_hand(letters, step, "step", "unread-run-ways-rita"),
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada, "reader": rita}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage, dmw_library=True))
