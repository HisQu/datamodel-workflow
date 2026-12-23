"""Spec: reading rounds over HTTP (validation study; Johannes, 9 Dec 15:57, "how we can let them all
validate the same output data"). The server keeps a round blind: while it is open, an
annotator reads only their own verdicts and the lead reads all; once the lead closes it,
every annotator reads every verdict. Annotators need no more than Readers have; opening a
round needs Curate on the project's knowledge data, and only a named lead exports. Every module
real on a disposable MongoDB; fictional people and texts only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import ApplicationResources
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND
from tests.api.project_groups import curate_kind
from tests.api.routes.data.knowledge_world import member, ok
from tests.api.test_pinned_library_reads import _merged
from tests.data.knowledge.test_reading_rounds import _two_statements
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def _label_list(name: str, *keys: str) -> dict[str, JsonValue]:
    return {
        "operation": "create",
        "content": {
            "kind": "label_list",
            "name": name,
            "description": "",
            "labels": [
                {
                    "key": key,
                    "name": key,
                    "description": "",
                    "guidelines": "",
                    "examples": [],
                    "ontology_terms": [],
                }
                for key in keys
            ],
        },
    }


def _verdicts(world: ApiWorld, path: str, headers: dict[str, str]) -> list[tuple[str, int]]:
    body = ok(world.client.get(f"{path}/documents/1", headers=headers))
    return sorted(
        (str(at(v, "annotator")), int(str(at(v, "number")))) for v in each(body, "verdicts")
    )


def _opening(api_world: ApiWorld, *annotators: str) -> dict[str, JsonValue]:
    """A round over one fictional result, with two label lists the lead merged."""
    client, lead, project = api_world.client, api_world.headers, api_world.project_id
    lead_id = str(at(ok(client.get("/api/accounts/sessions/current", headers=lead)), "user", "id"))
    errors, slots = (
        str(at(each(_merged(client, lead, project, lead_id, [edit]), "items")[0], "new"))
        for edit in (_label_list("Errors", "wrong_value"), _label_list("Slots", "date"))
    )
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    facts = _two_statements().model_copy(update={"project_id": project})
    assert client.portal is not None
    client.portal.call(partial(resources.knowledge.extractions.record, facts))
    return {
        "title": "Fictional round",
        "annotators": list(annotators),
        "documents": [{"sources": [str(facts.key)]}],
        "error_types": errors,
        "slot_types": slots,
    }


def test_a_round_stays_blind_to_its_annotators_until_the_lead_closes_it(
    api_world: ApiWorld,
) -> None:
    client, lead, project = api_world.client, api_world.headers, api_world.project_id
    lead_id = str(at(ok(client.get("/api/accounts/sessions/current", headers=lead)), "user", "id"))
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    ada, ada_id = member(api_world, "ada.reader@example.invalid", SystemGroup.READERS)
    bo, bo_id = member(api_world, "bo.reader@example.invalid", SystemGroup.READERS)
    cy, _ = member(api_world, "cy.reader@example.invalid", SystemGroup.READERS)
    _, outsider_id = member(api_world, "di.outsider@example.invalid", None)
    opening = _opening(api_world, ada_id, bo_id)
    rounds = f"/api/projects/{project}/knowledge-data/reading-rounds"
    # A Reader may judge in a round, not open one; the listing says so, so the web app offers
    # "Open a reading round" only to who may.
    assert client.post(rounds, headers=ada, json=opening).status_code == 403
    assert at(ok(client.get(rounds, headers=ada)), "may_open") is False
    curate_kind(client, lead, project, lead_id, KNOWLEDGE_DATA_CURATION_KIND)
    assert at(ok(client.get(rounds, headers=lead)), "may_open") is True
    statement_class = resources.knowledge.extractions.statement_class(project)
    assert at(ok(client.get(rounds, headers=lead)), "statement_class") == statement_class
    # Someone who may not judge in the project is no annotator: refused, naming the account.
    outside = client.post(rounds, headers=lead, json={**opening, "annotators": [outsider_id]})
    assert outside.status_code == 422, outside.text
    assert outsider_id in outside.text
    opened = ok(client.post(rounds, headers=lead, json=opening), 201)
    path = f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}"
    for headers, number in ((ada, 1), (bo, 2)):
        ok(
            client.put(
                f"{path}/documents/1/verdicts",
                headers=headers,
                json={"number": number, "verdict": "accept"},
            )
        )

    assert _verdicts(api_world, path, ada) == [(ada_id, 1)]
    assert _verdicts(api_world, path, bo) == [(bo_id, 2)]
    assert _verdicts(api_world, path, lead) == sorted([(ada_id, 1), (bo_id, 2)])
    # Progress counts by kind (contract R); this world binds no view, so each statement is a claim.
    claim = {"claim": 1}
    progress = ("documents", 0, "progress")
    hers = at(ok(client.get(path, headers=ada)), *progress)
    assert hers == {"erased": False, "units": {"claim": 2}, "judged": {ada_id: claim}}, "blind"
    everyones = {ada_id: claim, bo_id: claim}
    assert at(ok(client.get(path, headers=lead)), *progress, "judged") == everyones
    # Labels that name no ontology terms apply to every statement.
    applying = at(ok(client.get(f"{path}/documents/1", headers=ada)), "applying")
    assert applying == {"1": ["wrong_value"], "2": ["wrong_value"]}
    assert client.get(path, headers=cy).status_code == 404, "a reader outside the round"
    assert client.get(f"{path}/export", headers=ada).status_code == 403
    assert client.post(f"{path}/close", headers=ada).status_code == 403

    ok(client.post(f"{path}/close", headers=lead))
    late = client.put(
        f"{path}/documents/1/verdicts", headers=ada, json={"number": 2, "verdict": "accept"}
    )
    assert late.status_code == 409, late.text
    assert at(late.json(), "details", "reason") == "reading_round_closed", "a reader is told why"

    assert _verdicts(api_world, path, ada) == sorted([(ada_id, 1), (bo_id, 2)])
    csv = client.get(f"{path}/export", headers=lead, params={"table": "statements"})
    assert csv.status_code == 200, csv.text
    assert len(csv.text.strip().splitlines()) == 1 + 2 * 2, "a header, then statement by annotator"


def test_a_rounds_verdicts_are_read_by_its_named_leads(api_world: ApiWorld) -> None:
    """Johannes, 19 Dec: who may run reading rounds assigns ("its up to the ones who make those
    reading rounds and have rights to do reading riound to assign users"); 22 Dec, on that
    right acting as a lead of every round: "i thought we were particular on what we wanted?".
    So a holder manages a round and reads its verdicts only once named a lead; a named lead
    without the right reads them all and closes; a reader's view is the reader's."""
    client, lead, project = api_world.client, api_world.headers, api_world.project_id
    lead_id = str(at(ok(client.get("/api/accounts/sessions/current", headers=lead)), "user", "id"))
    ada, ada_id = member(api_world, "ada.reader@example.invalid", SystemGroup.READERS)
    bo, bo_id = member(api_world, "bo.reader@example.invalid", SystemGroup.READERS)
    di, di_id = member(api_world, "di.curator@example.invalid", SystemGroup.READERS)
    ed, ed_id = member(api_world, "ed.reader@example.invalid", SystemGroup.READERS)
    for holder in (lead_id, di_id, bo_id):
        curate_kind(client, lead, project, holder, KNOWLEDGE_DATA_CURATION_KIND)
    rounds = f"/api/projects/{project}/knowledge-data/reading-rounds"
    opened = ok(client.post(rounds, headers=lead, json=_opening(api_world, ada_id, bo_id)), 201)
    path = f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}"
    for headers, number in ((ada, 1), (bo, 2)):
        verdict = {"number": number, "verdict": "accept"}
        ok(client.put(f"{path}/documents/1/verdicts", headers=headers, json=verdict))

    # A holder neither named nor reading: the round, its people, no verdict and no count.
    managed = ok(client.get(path, headers=di))
    assert (at(managed, "sees"), at(managed, "holds_right")) == ("none", True)
    assert at(managed, "documents", 0, "progress") is None, "progress is a lead's view"
    assert at(managed, "may_delete") is False, "others judged, though the holder sees none"
    assert at(opened, "round_id") in {
        str(at(r, "round_id")) for r in each(ok(client.get(rounds, headers=di)), "items")
    }
    assert client.get(f"{path}/documents/1", headers=di).status_code == 404
    assert client.get(f"{path}/export", headers=di).status_code == 403
    assert client.post(f"{path}/close", headers=di).status_code == 403
    # A holder who reads and does not lead has the reader's view: their own while it is blind.
    assert _verdicts(api_world, path, bo) == [(bo_id, 2)]
    assert at(ok(client.get(path, headers=bo)), "sees") == "own"
    assert _verdicts(api_world, path, ada) == [(ada_id, 1)], "a reader's view is unchanged"
    # Taken off as a reader, a holder counts nobody's verdicts, their own earlier one neither.
    off = {"leads": [lead_id], "readers": [[ada_id]]}
    assert client.put(f"{path}/people", headers=lead, json=off).status_code == 204
    for listed in (
        ok(client.get(path, headers=bo)),
        each(ok(client.get(rounds, headers=bo)), "items")[0],
    ):
        progress = at(listed, "documents", 0, "progress")
        assert (at(listed, "sees"), progress, at(listed, "may_delete")) == ("none", None, False)

    # Named a lead (by themselves, as the right allows), the holder reads every verdict.
    people = {"leads": [lead_id, di_id, ed_id], "readers": [[ada_id, bo_id]]}
    assert client.put(f"{path}/people", headers=di, json=people).status_code == 204
    assert _verdicts(api_world, path, di) == sorted([(ada_id, 1), (bo_id, 2)])
    assert client.get(f"{path}/export", headers=di).status_code == 200
    # A named lead without the right reads every verdict and closes the round.
    named = ok(client.get(path, headers=ed))
    assert (at(named, "sees"), at(named, "holds_right")) == ("all", False)
    assert _verdicts(api_world, path, ed) == sorted([(ada_id, 1), (bo_id, 2)])
    assert at(ok(client.get(path, headers=ada)), "sees") == "own"
    ok(client.post(f"{path}/close", headers=ed))
    assert _verdicts(api_world, path, ada) == sorted([(ada_id, 1), (bo_id, 2)]), "then all"


def test_a_lead_changes_who_takes_part_and_deletes_a_round_nobody_judged(
    api_world: ApiWorld,
) -> None:
    """Issues #288 and #292 (Johannes, 18 Dec): readers per document and after opening, more
    than one lead, and deleting an empty round. Who is added needs the part's permission; who
    holds the right to run reading rounds manages every round (19 Dec)."""
    client, lead, project = api_world.client, api_world.headers, api_world.project_id
    lead_id = str(at(ok(client.get("/api/accounts/sessions/current", headers=lead)), "user", "id"))
    ada, ada_id = member(api_world, "ada.reader@example.invalid", SystemGroup.READERS)
    cy, cy_id = member(api_world, "cy.reader@example.invalid", SystemGroup.READERS)
    curate_kind(client, lead, project, lead_id, KNOWLEDGE_DATA_CURATION_KIND)
    rounds = f"/api/projects/{project}/knowledge-data/reading-rounds"
    opened = ok(client.post(rounds, headers=lead, json=_opening(api_world, ada_id)), 201)
    path = f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}"
    assert at(opened, "may_delete") is True
    assert client.get(path, headers=cy).status_code == 404

    added = {"leads": [lead_id], "readers": [[ada_id, cy_id]]}
    assert client.put(f"{path}/people", headers=ada, json=added).status_code == 403, "a reader"
    assert client.put(f"{path}/people", headers=lead, json=added).status_code == 204
    assert at(ok(client.get(path, headers=lead)), "documents", 0, "readers") == [ada_id, cy_id]
    assert at(ok(client.get(path, headers=cy)), "documents", 0, "readers") == [cy_id]
    # Anyone who may take part may lead (19 Dec); someone outside the project may not.
    _, outsider_id = member(api_world, "eve.outsider@example.invalid", None)
    outside = {"leads": [lead_id, outsider_id], "readers": [[ada_id]]}
    refused = client.put(f"{path}/people", headers=lead, json=outside)
    assert refused.status_code == 422, refused.text
    assert at(refused.json(), "details") == {
        "annotator": outsider_id,
        "reason": "round_person_not_allowed",
    }, "the web app says why"
    co_lead = {"leads": [lead_id, cy_id], "readers": [[ada_id, cy_id]]}
    assert client.put(f"{path}/people", headers=lead, json=co_lead).status_code == 204
    assert client.put(f"{path}/people", headers=cy, json=co_lead).status_code == 403, (
        "a lead without the right reads every verdict but does not change who takes part"
    )
    assert client.delete(path, headers=cy).status_code == 403, "nor deletes the round"
    # Johannes, 19 Dec: who holds the right to run reading rounds assigns, with no limits: a
    # curator outside the round takes it over and reads in it too; the opener, no longer named
    # a lead, still manages it by that right.
    di, di_id = member(api_world, "di.curator@example.invalid", SystemGroup.READERS)
    curate_kind(client, lead, project, di_id, KNOWLEDGE_DATA_CURATION_KIND)
    assert at(ok(client.get(path, headers=di)), "holds_right") is True
    taken_over = {"leads": [di_id], "readers": [[ada_id, di_id]]}
    assert client.put(f"{path}/people", headers=di, json=taken_over).status_code == 204
    assert at(ok(client.get(path, headers=lead)), "leads") == [di_id]

    assert client.delete(path, headers=ada).status_code == 403
    assert client.delete(path, headers=lead).status_code == 204
    assert client.get(path, headers=lead).status_code == 404
    assert each(ok(client.get(rounds, headers=lead)), "items") == []


def test_the_runs_a_round_is_opened_from_list_only_their_results(api_world: ApiWorld) -> None:
    """The Runs door: the results the ticked Runs recorded, and none of another Run's."""
    client, project = api_world.client, api_world.project_id
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    facts = _two_statements().model_copy(update={"project_id": project})
    assert client.portal is not None
    client.portal.call(partial(resources.knowledge.extractions.record, facts))
    listing = f"/api/projects/{project}/knowledge-data/extractions"
    ran = ok(client.get(listing, params={"runs": [facts.thread_id]}, headers=api_world.headers))
    assert [at(item, "source") for item in each(ran, "items")] == [str(facts.key)]
    other = {"runs": [api_world.thread_id]}
    assert each(ok(client.get(listing, params=other, headers=api_world.headers)), "items") == []
    too_many = {"runs": [api_world.thread_id] * 101}
    assert client.get(listing, params=too_many, headers=api_world.headers).status_code == 422
