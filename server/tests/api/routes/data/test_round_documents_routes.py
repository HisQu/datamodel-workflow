"""Spec: adding documents to an open reading round and taking them out of the reading, over HTTP
(knowledge-data.md, "The documents of an open round"; C-B3; PRV-184). Who holds the right to run
reading rounds does it, leading or not, and sees no more for it; a named lead without the right
and a reader do not. Someone taken off a document they gave something on is told so; to anyone
else it is not found. Every module real on a disposable MongoDB; fictional people and texts
only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import ApplicationResources
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND
from tests.api.project_groups import curate_kind
from tests.api.routes.data.knowledge_world import member, ok
from tests.api.routes.data.test_reading_round_routes import _opening
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_reading_rounds import _two_statements
from tests.support import at, each

if TYPE_CHECKING:
    from httpx2 import Response
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

NO_LONGER: Final = "reading_document_no_longer_yours"
VERDICT: Final[JsonValue] = {"number": 1, "verdict": "accept"}


def _recorded(world: ApiWorld, entry: int, project: str) -> dict[str, JsonValue]:
    """A fictional result, recorded in the project, as a document to add."""
    client = world.client
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    facts = _two_statements().model_copy(update={"project_id": project, "output_entry": entry})
    assert client.portal is not None
    client.portal.call(partial(resources.knowledge.extractions.record, facts))
    return {"sources": [str(facts.key)]}


def _reason(refused: Response) -> object:
    details = refused.json()["details"]
    return details.get("reason")


def test_a_document_taken_out_leaves_the_others_verdicts_where_they_are(
    api_world: ApiWorld,
) -> None:
    client, lead, project = api_world.client, api_world.headers, api_world.project_id
    lead_id = str(at(ok(client.get("/api/accounts/sessions/current", headers=lead)), "user", "id"))
    ada, ada_id = member(api_world, "ada.reader@example.invalid", SystemGroup.READERS)
    bo, bo_id = member(api_world, "bo.reader@example.invalid", SystemGroup.READERS)
    curate_kind(client, lead, project, lead_id, KNOWLEDGE_DATA_CURATION_KIND)
    opening = _opening(api_world, ada_id)
    opened = ok(
        client.post(
            f"/api/projects/{project}/knowledge-data/reading-rounds", headers=lead, json=opening
        ),
        201,
    )
    path = f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}"
    added = {
        "documents": [
            _recorded(api_world, 21, project),
            {**_recorded(api_world, 23, project), "readers": [ada_id, bo_id]},
        ]
    }
    assert client.post(f"{path}/documents", headers=lead, json=added).status_code == 204
    # The readers as a page opened before the two were added sends them: refused, nothing lost.
    stale = {"leads": [lead_id], "readers": [[ada_id]]}
    assert client.put(f"{path}/people", headers=lead, json=stale).status_code == 409
    assert len(each(ok(client.get(path, headers=lead)), "documents")) == 3
    verdicts = {n: f"{path}/documents/{n}/verdicts" for n in (1, 2, 3)}
    for number, headers in ((2, ada), (3, ada), (3, bo)):
        ok(client.put(verdicts[number], headers=headers, json=VERDICT))
    readings = ok(client.get(f"{path}/documents/3", headers=lead))

    out = {"leads": [lead_id], "readers": [[ada_id], [], [ada_id, bo_id]]}
    assert client.put(f"{path}/people", headers=lead, json=out).status_code == 204

    assert ok(client.get(f"{path}/documents/3", headers=lead)) == readings
    assert ok(client.get(f"{path}/documents/3", headers=bo))["verdicts"], "number 3 is still 3"
    kept = ok(client.get(f"{path}/documents/2", headers=lead))
    assert [at(verdict, "annotator") for verdict in each(kept, "verdicts")] == [ada_id]
    # Ada judged on document 2, so she is told; Bo never read it, so to him it is not there.
    for refused in (
        client.get(f"{path}/documents/2", headers=ada),
        client.put(verdicts[2], headers=ada, json=VERDICT),
        client.put(
            f"{path}/documents/2/reading", headers=ada, json={"missing": [], "seconds_added": 3}
        ),
        client.put(f"{path}/documents/2/sent", headers=ada),
    ):
        assert (refused.status_code, _reason(refused)) == (404, NO_LONGER)
    unread = client.get(f"{path}/documents/2", headers=bo)
    assert (unread.status_code, _reason(unread)) == (404, None)
    assert _reason(client.get(f"{path}/documents/9", headers=ada)) is None, "no such number"

    # Bo's last document in the round: he is told at that document, and the round is gone.
    out["readers"] = [[ada_id], [], [ada_id]]
    assert client.put(f"{path}/people", headers=lead, json=out).status_code == 204
    assert _reason(client.get(f"{path}/documents/3", headers=bo)) == NO_LONGER
    assert client.get(path, headers=bo).status_code == 404

    # Given back, what Ada judged is hers again.
    out["readers"] = [[ada_id], [ada_id], [ada_id]]
    assert client.put(f"{path}/people", headers=lead, json=out).status_code == 204
    back = ok(client.get(f"{path}/documents/2", headers=ada))
    assert [at(verdict, "number") for verdict in each(back, "verdicts")] == [1]


def test_who_runs_reading_rounds_adds_documents_and_sees_no_more_for_it(
    api_world: ApiWorld,
) -> None:
    client, lead, project = api_world.client, api_world.headers, api_world.project_id
    lead_id = str(at(ok(client.get("/api/accounts/sessions/current", headers=lead)), "user", "id"))
    ada, ada_id = member(api_world, "ada.reader@example.invalid", SystemGroup.READERS)
    di, di_id = member(api_world, "di.curator@example.invalid", SystemGroup.READERS)
    ed, ed_id = member(api_world, "ed.reader@example.invalid", SystemGroup.READERS)
    cy, _ = member(api_world, "cy.reader@example.invalid", SystemGroup.READERS)
    _, outsider_id = member(api_world, "eve.outsider@example.invalid", None)
    for holder in (lead_id, di_id):
        curate_kind(client, lead, project, holder, KNOWLEDGE_DATA_CURATION_KIND)
    opened = ok(
        client.post(
            f"/api/projects/{project}/knowledge-data/reading-rounds",
            headers=lead,
            json=_opening(api_world, ada_id),
        ),
        201,
    )
    path = f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}"
    named = {"leads": [lead_id, ed_id], "readers": [[ada_id]]}
    assert client.put(f"{path}/people", headers=lead, json=named).status_code == 204
    ok(client.put(f"{path}/documents/1/verdicts", headers=ada, json=VERDICT))
    second = {"documents": [_recorded(api_world, 21, project)]}

    # A named lead without the right, a reader and someone outside the round.
    for headers, status in ((ed, 403), (ada, 403), (cy, 404)):
        assert client.post(f"{path}/documents", headers=headers, json=second).status_code == status
    assert client.put(f"{path}/people", headers=ed, json=named).status_code == 403
    assert len(each(ok(client.get(path, headers=lead)), "documents")) == 1

    # A holder who neither leads nor reads: the documents and their readers, as before.
    assert client.post(f"{path}/documents", headers=di, json=second).status_code == 204
    out = {"leads": [lead_id, ed_id], "readers": [[], [ada_id]]}
    assert client.put(f"{path}/people", headers=di, json=out).status_code == 204
    managed = ok(client.get(path, headers=di))
    assert [at(document, "readers") for document in each(managed, "documents")] == [[], [ada_id]]
    assert at(managed, "sees") == "none"
    assert [at(document, "progress") for document in each(managed, "documents")] == [None, None]
    for number in (1, 2):
        hidden = client.get(f"{path}/documents/{number}", headers=di)
        assert (hidden.status_code, _reason(hidden)) == (404, None), "nor whether it was judged"
    assert client.get(f"{path}/export", headers=di).status_code == 403

    # What cannot enter a round: a stranger's reading, another project's result, the same twice.
    third = _recorded(api_world, 23, project)
    stranger = {"documents": [{**third, "readers": [outsider_id]}]}
    refused = client.post(f"{path}/documents", headers=lead, json=stranger)
    assert (refused.status_code, _reason(refused)) == (422, "round_person_not_allowed")
    foreign = {"documents": [_recorded(api_world, 25, fictional.PROJECT)]}
    assert client.post(f"{path}/documents", headers=lead, json=foreign).status_code == 404
    twice = client.post(f"{path}/documents", headers=lead, json=second)
    assert (twice.status_code, _reason(twice)) == (409, "reading_document_in_round")

    ok(client.post(f"{path}/close", headers=ed))
    late = client.post(f"{path}/documents", headers=lead, json={"documents": [third]})
    assert (late.status_code, _reason(late)) == (409, "reading_round_closed")


def test_a_lead_who_read_a_document_still_opens_it_and_is_told_when_judging(
    api_world: ApiWorld,
) -> None:
    client, lead, project = api_world.client, api_world.headers, api_world.project_id
    lead_id = str(at(ok(client.get("/api/accounts/sessions/current", headers=lead)), "user", "id"))
    curate_kind(client, lead, project, lead_id, KNOWLEDGE_DATA_CURATION_KIND)
    opened = ok(
        client.post(
            f"/api/projects/{project}/knowledge-data/reading-rounds",
            headers=lead,
            json=_opening(api_world, lead_id),
        ),
        201,
    )
    path = f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}"
    ok(client.put(f"{path}/documents/1/verdicts", headers=lead, json=VERDICT))
    out = {"leads": [lead_id], "readers": [[]]}
    assert client.put(f"{path}/people", headers=lead, json=out).status_code == 204

    assert len(each(ok(client.get(f"{path}/documents/1", headers=lead)), "verdicts")) == 1
    late = client.put(f"{path}/documents/1/verdicts", headers=lead, json=VERDICT)
    assert (late.status_code, _reason(late)) == (404, NO_LONGER)
