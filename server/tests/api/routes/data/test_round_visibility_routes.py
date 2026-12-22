"""Spec: what a caller is served of a reading round is what they may see of it, in the round's read
and in the project's list alike (knowledge-data.md, "Who reads and manages what"; PRV-185). A
reader: their own documents, under the round's numbers, and no one else. A named lead: every
document, reader and count. Who holds the right to run reading rounds without leading one: every
document and its readers, and how far they got only where they read themselves. Every module real
on a disposable MongoDB; fictional people and texts only."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import Action, SystemGroup
from dmw.accounts.services.access_control import AccessControl
from dmw.api.resources import ApplicationResources
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND, ExtractionFacts
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import compact_json_text
from tests.api.project_groups import curate_kind, leave_project_group
from tests.api.routes.data.knowledge_world import member, ok
from tests.api.routes.data.test_reading_round_routes import _opening
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_reading_rounds import _two_statements
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.accounts import Principal
    from dmw.accounts.domain.permissions import Resource
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

BLIND: Final = pytest.mark.parametrize("blind", [True, False])
CLAIM: Final = {"claim": 1}
"""One statement judged; the world binds no view, so each statement is a claim."""


@dataclass(frozen=True, slots=True)
class _Person:
    headers: dict[str, str]
    id: str


@dataclass(frozen=True, slots=True)
class _Round:
    """A round of three documents: Ada reads the first and the third, Bo the second and the
    third, Hal, who may run reading rounds, the third. Each judged the first statement of what
    they read. Ed leads it without that right; Di holds the right and is not named in it."""

    world: ApiWorld
    path: str
    results: tuple[ExtractionFacts, ...]
    people: dict[str, _Person]

    def served(self, name: str) -> dict[str, JsonValue]:
        """The round as `name` is served it: the same by its own read and in the list."""
        client, headers = self.world.client, self.people[name].headers
        read = ok(client.get(self.path, headers=headers))
        rounds = f"/api/projects/{self.world.project_id}/knowledge-data/reading-rounds"
        assert each(ok(client.get(rounds, headers=headers)), "items") == [read]
        return read

    def document(self, name: str, number: int) -> dict[str, JsonValue]:
        path = f"{self.path}/documents/{number}"
        return ok(self.world.client.get(path, headers=self.people[name].headers))

    def set_readers(self, *readers: list[str]) -> None:
        body: JsonValue = {
            "leads": [self.people["lead"].id, self.people["ed"].id],
            "readers": [[self.people[name].id for name in names] for names in readers],
        }
        headers = self.people["lead"].headers
        changed = self.world.client.put(f"{self.path}/people", headers=headers, json=body)
        assert changed.status_code == 204, changed.text

    def ids(self, *names: str) -> list[str]:
        return [self.people[name].id for name in names]


def _recorded(world: ApiWorld, entry: int) -> ExtractionFacts:
    """A fictional result on a document of its own."""
    text = _two_statements().model_dump_json()
    facts = ExtractionFacts.model_validate_json(
        text.replace(fictional.DOCUMENT, f"{ItemId.generate()}@{'1' * 40}")
    ).model_copy(update={"project_id": world.project_id, "output_entry": entry})
    resources = world.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert world.client.portal is not None
    world.client.portal.call(partial(resources.knowledge.extractions.record, facts))
    return facts


def _judged_round(world: ApiWorld, *, blind: bool = True) -> _Round:
    client, project = world.client, world.project_id
    session = ok(client.get("/api/accounts/sessions/current", headers=world.headers))
    people = {"lead": _Person(world.headers, str(at(session, "user", "id")))}
    for name in ("ada", "bo", "hal", "ed", "di"):
        email = f"{name}@example.invalid"
        people[name] = _Person(*member(world, email, SystemGroup.READERS))
    for name in ("lead", "hal", "di"):
        curate_kind(client, world.headers, project, people[name].id, KNOWLEDGE_DATA_CURATION_KIND)
    results = tuple(_recorded(world, entry) for entry in (21, 23, 25))
    readers = (["ada"], ["bo"], ["ada", "bo", "hal"])
    opening: JsonValue = {
        **_opening(world),
        "blind": blind,
        "documents": [
            {"sources": [str(facts.key)], "readers": [people[name].id for name in names]}
            for facts, names in zip(results, readers, strict=True)
        ],
    }
    rounds = f"/api/projects/{project}/knowledge-data/reading-rounds"
    opened = ok(client.post(rounds, headers=world.headers, json=opening), 201)
    path = f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}"
    found = _Round(world, path, results, people)
    found.set_readers(*readers)
    for number, names in enumerate(readers, start=1):
        for name in names:
            verdict = {"number": 1, "verdict": "accept"}
            judged = f"{path}/documents/{number}/verdicts"
            ok(client.put(judged, headers=people[name].headers, json=verdict))
    return found


def _numbers(served: dict[str, JsonValue]) -> list[object]:
    return [at(document, "number") for document in each(served, "documents")]


def _names_no_one_else(found: _Round, reader: str, unread: ExtractionFacts) -> None:
    text = compact_json_text(found.served(reader))
    others = {name for name, person in found.people.items() if person.id in text} - {reader}
    assert others == set(), "a reader is told of no one else"
    assert unread.document not in text
    assert str(unread.key) not in text


@BLIND
def test_a_reader_is_told_of_no_one_else_and_of_no_document_they_do_not_read(
    api_world: ApiWorld,
    blind: bool,  # noqa: FBT001 - parametrized
) -> None:
    """Whatever the answer holds is searched, so a field added later is held to this too."""
    found = _judged_round(api_world, blind=blind)
    _names_no_one_else(found, "ada", found.results[1])
    _names_no_one_else(found, "bo", found.results[0])

    ok(api_world.client.post(f"{found.path}/close", headers=found.people["ed"].headers))
    _names_no_one_else(found, "ada", found.results[1])


def test_a_reader_is_served_their_documents_under_the_rounds_numbers(api_world: ApiWorld) -> None:
    found = _judged_round(api_world)
    ada = found.people["ada"].id
    served = found.served("ada")
    assert each(served, "documents") == [
        {
            "number": number,
            "document": facts.document,
            "sources": [str(facts.key)],
            "assembled": False,
            "readers": [ada],
            "part": facts.document,
            "progress": {"erased": False, "units": {"claim": 2}, "judged": {ada: CLAIM}},
        }
        for number, facts in ((1, found.results[0]), (3, found.results[2]))
    ]
    assert (each(served, "leads"), each(served, "annotators")) == ([], [ada])
    for number in _numbers(served):
        verdicts = each(found.document("ada", int(str(number))), "verdicts")
        assert [at(verdict, "annotator") for verdict in verdicts] == [ada]

    # Taken off the first, she is served the third alone, and its number stays.
    found.set_readers([], ["bo"], ["ada", "bo", "hal"])
    assert _numbers(found.served("ada")) == [3]


def test_a_named_lead_is_served_every_document_its_readers_and_how_far_each_got(
    api_world: ApiWorld,
) -> None:
    found = _judged_round(api_world)
    read = [found.ids("ada"), found.ids("bo"), found.ids("ada", "bo", "hal")]
    for name, right in (("ed", False), ("lead", True)):
        served = found.served(name)
        assert (at(served, "sees"), at(served, "holds_right")) == ("all", right)
        assert each(served, "leads") == found.ids("lead", "ed")
        assert each(served, "annotators") == found.ids("ada", "bo", "hal")
        documents = each(served, "documents")
        assert [at(document, "readers") for document in documents] == read
        judged = [at(document, "progress", "judged") for document in documents]
        assert judged == [dict.fromkeys(ids, CLAIM) for ids in read]


@BLIND
def test_who_runs_rounds_is_served_the_documents_and_readers_and_only_their_own_progress(
    api_world: ApiWorld,
    blind: bool,  # noqa: FBT001 - parametrized
) -> None:
    found = _judged_round(api_world, blind=blind)
    read = [found.ids("ada"), found.ids("bo"), found.ids("ada", "bo", "hal")]
    own = {"erased": False, "units": {"claim": 2}, "judged": {found.people["hal"].id: CLAIM}}
    for name, progress in (("di", [None, None, None]), ("hal", [None, None, own])):
        served = found.served(name)
        assert each(served, "leads") == found.ids("lead", "ed")
        assert each(served, "annotators") == found.ids("ada", "bo", "hal")
        documents = each(served, "documents")
        assert _numbers(served) == [1, 2, 3]
        assert [at(document, "readers") for document in documents] == read
        assert [at(document, "progress") for document in documents] == progress


def test_a_closed_rounds_reader_and_its_lead_mean_the_same_person_by_a_number(
    api_world: ApiWorld,
) -> None:
    """A reader reads the others' verdicts on their documents once the round is closed, each under
    the reader's place in the round; Hal, who reads in it no more, has none, and Di, who reads
    in it and gave nothing here, is the lead's to know. How long someone read, and that Hal
    opened it without a comment, is the export's alone."""
    found = _judged_round(api_world)
    assert found.document("bo", 3)["reader_numbers"] == {found.people["bo"].id: 2}, "blind"
    reading = {"missing": [{"quote": "Ada", "slot_type": "date"}], "seconds_added": 40}
    saved = f"{found.path}/documents/3/reading"
    for name in ("ada", "bo"):
        headers = found.people[name].headers
        assert "seconds" not in ok(api_world.client.put(saved, headers=headers, json=reading))
    opened: JsonValue = {"missing": [], "seconds_added": 5}
    ok(api_world.client.put(saved, headers=found.people["hal"].headers, json=opened))
    ok(api_world.client.post(f"{found.path}/close", headers=found.people["ed"].headers))
    found.set_readers(["di", "ada"], ["bo"], ["ada"])

    lead = dict(zip(found.ids("di", "ada", "bo"), (1, 2, 3), strict=True))
    reader = {person: number for person, number in lead.items() if number > 1}
    for name, numbers in (("ed", lead), ("ada", reader)):
        document = found.document(name, 3)
        annotators = {at(verdict, "annotator") for verdict in each(document, "verdicts")}
        assert annotators == set(found.ids("ada", "bo", "hal"))
        assert at(document, "reader_numbers") == numbers
        readings = each(document, "readings")
        assert {at(each_one, "annotator") for each_one in readings} == set(found.ids("ada", "bo"))
        assert "seconds" not in compact_json_text(document)


@pytest.mark.parametrize("change", ["people", "documents"])
def test_a_change_made_as_the_right_is_given_takes_who_is_there_as_there(
    api_world: ApiWorld, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    """Only who is added must be able to take part; a reader there stays without it. Hal is given
    the right between the round's read and the change's own check, here by answering the first
    as before the grant."""
    found = _judged_round(api_world)
    bo, lead = found.people["bo"].id, api_world.headers
    leave_project_group(api_world.client, lead, api_world.project_id, SystemGroup.READERS, bo)
    answered = AccessControl.can

    async def before_the_grant(
        access: AccessControl, principal: Principal, action: Action, resource: Resource
    ) -> bool:
        return action is not Action.REVIEW_CHANGE and await answered(
            access, principal, action, resource
        )

    monkeypatch.setattr(AccessControl, "can", before_the_grant)
    headers = found.people["hal"].headers
    if change == "people":
        body: JsonValue = {
            "leads": [*found.ids("lead", "ed")],
            "readers": [[*found.ids("ada")], [bo], [*found.ids("ada", "bo", "hal")]],
        }
        changed = api_world.client.put(f"{found.path}/people", headers=headers, json=body)
    else:
        added = _recorded(api_world, 27)
        body = {"documents": [{"sources": [str(added.key)], "readers": [bo]}]}
        changed = api_world.client.post(f"{found.path}/documents", headers=headers, json=body)
    assert changed.status_code == 204, changed.text
