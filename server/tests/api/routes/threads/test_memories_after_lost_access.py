"""A memory's passages and a host offer's title are read for the person asking, each time
(`RunVisibility`): whoever may not read a Run has its entries' references and nothing it says.
Spec: memory.md MEM-2, "Who may", and MEM-7; threads.md, "Host offers". Cleo's Run and Ben's own;
both are Contributors, who read each other's Runs while See others' Runs is on for them.
Fictional people and texts only."""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING, Final, cast
from uuid import UUID

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY
from dmw.content.public.process import WorkflowPurpose
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import MemoryId, ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads import MemoryDraft, MemoryState, SourceDraft
from dmw.threads.services.thread_actions.run_admission import RunAdmission
from tests.api.routes.threads.test_run_visibility_routes import _fork, _hand_over
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.routes.threads.test_writes_name_their_reader import (
    QUOTE,
    _online,
    _post,
    _say,
    _start,
)
from tests.api.run_members import Member, start_run, switch_off
from tests.api.threads_setup import (
    ApiWorld,
    _commit,
    _new,
    _ok,
    accept_turn,
    connected_connector,
)
from tests.support import at, each, facts_of, through_entry
from tests.threads.memories.test_memory_threads import _MEMORY_INPUT, _human
from tests.threads.process_support import use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.resources import ApplicationResources

pytest_plugins = ("tests.api.routes.threads.test_run_visibility_routes",)  # its `world`
pytestmark = pytest.mark.mongo_integration

CONTRIBUTORS: Final = SystemGroup.CONTRIBUTORS
OWN_RUNS: Final = ("view", "propose")
EVERY_RUN: Final = (*OWN_RUNS, "see_others_runs")
CLEOS, BENS = "Cleo reads the register", "Ben reads the register"
OPENING: Final = "Dates before 1582"


@dataclass(frozen=True)
class Shared:
    world: ApiWorld
    cleo: Member
    ben: Member
    run: str
    """Cleo's Run, in which only Cleo wrote."""
    entry: str
    own: str
    """The entry of the same words in Ben's own Run."""

    @property
    def resources(self) -> ApplicationResources:
        return cast(
            "ApplicationResources", self.world.client.app_state[APPLICATION_RESOURCES_STATE_KEY]
        )

    def path(self, memory_id: object) -> str:
        return f"/api/projects/{self.world.project_id}/memories/{memory_id}"

    def grant(self, permissions: tuple[str, ...]) -> None:
        """All the Contributors may do from now on."""
        switch_off(self.world, CONTRIBUTORS, *permissions)

    def keep(self, *sources: tuple[str, str]) -> dict[str, JsonValue]:
        given = [{"entry": entry, "quote": quote} for entry, quote in sources]
        path = f"/projects/{self.world.project_id}/memories"
        kept = _post(self.world, self.ben, path, title="Calendar", note="Mine", sources=given)
        return _ok(kept, 201)

    def listed(self, query: str = "") -> list[object]:
        path = f"/api/projects/{self.world.project_id}/memories{query}"
        read = self.world.client.get(path, headers=self.ben.headers)
        assert read.status_code == 200, read.text
        return each(read.json())

    def remove(self, run: str) -> None:
        """The Run's record goes, as an erasure leaves it."""
        portal = self.world.client.portal
        records = self.resources.database_connection.document_collection("threads_threads")
        query: dict[str, object] = {"_id": UUID(run)}
        assert portal is not None
        assert portal.call(records.delete_one, query)

    def offers(self) -> list[object]:
        read = self.world.client.get("/api/host-offers", headers=self.ben.headers)
        assert read.status_code == 200, read.text
        return each(read.json())


def _run_with_passage(world: ApiWorld, member: Member, title: str) -> tuple[str, str]:
    run = start_run(world, member.headers, title, None)
    return run, f"{run}#{_ok(_say(world, member, run), 201)['number']}"


@pytest.fixture
def shared(world: ApiWorld) -> Shared:
    cleo, ben = Member(world, "Cleo", CONTRIBUTORS), Member(world, "Ben", CONTRIBUTORS)
    run, entry = _run_with_passage(world, cleo, CLEOS)
    return Shared(world, cleo, ben, run, entry, _run_with_passage(world, ben, BENS)[1])


def _whole(entry: str, title: str, start: int, end: int, text: str) -> dict[str, object]:
    return {"entry": entry, "thread_title": title, "start": start, "end": end, "text": text}


def _missing(entry: str) -> dict[str, object]:
    return {"entry": entry, "thread_title": None, "start": None, "end": None, "text": None}


def test_a_missing_passage_is_four_nulls_beside_a_whole_one(shared: Shared) -> None:
    """Every answer that holds the memory follows the permission as it goes and comes back. Two
    passages of one entry stay two, in their order; the title and the note stay Ben's."""
    client, headers = shared.world.client, shared.ben.headers
    kept = shared.keep((shared.entry, QUOTE), (shared.own, QUOTE), (shared.entry, OPENING))
    own = _whole(shared.own, BENS, 18, 44, "follow the Julian calendar")
    whole = [
        _whole(shared.entry, CLEOS, 18, 44, "follow the Julian calendar"),
        own,
        _whole(shared.entry, CLEOS, 0, 17, "Dates before 1582"),
    ]
    path, wording = shared.path(kept["memory_id"]), {"title": "Calendar", "note": "Mine"}

    assert kept["sources"] == whole
    for granted, expected in (
        (OWN_RUNS, [_missing(shared.entry), own, _missing(shared.entry)]),
        (EVERY_RUN, whole),
    ):
        shared.grant(granted)
        (listed,), (everywhere,) = (
            shared.listed(),
            each(client.get("/api/memories", headers=headers).json()),
        )
        for answer in (
            listed,
            everywhere,
            _ok(client.get(path, headers=headers)),
            _ok(client.patch(path, headers=headers, json=wording)),
            _ok(client.post(f"{path}/retire", headers=headers)),
            _ok(client.post(f"{path}/restore", headers=headers)),
        ):
            assert at(answer, "sources") == expected
            assert (at(answer, "title"), at(answer, "note")) == ("Calendar", "Mine")
            assert (at(answer, "may_confirm"), at(answer, "may_discard")) == (False, False)


def test_a_run_or_entry_that_is_gone_leaves_the_list_readable_and_a_damaged_log_does_not(
    shared: Shared,
) -> None:
    world, ben = shared.world, shared.ben
    portal, stored = world.client.portal, shared.resources.threads.memories.storage.memories
    assert portal is not None
    bens = shared.own.partition("#")[0]
    kept = shared.keep((shared.entry, QUOTE), (shared.own, QUOTE))
    memory = portal.call(stored.find, MemoryId.parse(str(kept["memory_id"])))
    assert memory is not None
    beyond = ThreadEntryRef(ThreadId.parse(bens), 999)
    source = replace(memory.sources[1], entry=beyond)
    planted = replace(memory, memory_id=MemoryId.generate(), sources=(source,), kept_in=None)
    planted = replace(planted, state=MemoryState.STALE)
    portal.call(stored.insert, planted)

    shared.remove(shared.run)
    found = {str(at(memory, "memory_id")): at(memory, "sources") for memory in shared.listed()}
    own = _whole(shared.own, BENS, 18, 44, "follow the Julian calendar")
    assert found == {
        str(kept["memory_id"]): [_missing(shared.entry), own],
        str(planted.memory_id): [_missing(str(beyond))],
    }

    fork = _fork(world, ben.headers, "Fictional fork", bens)
    forks = shared.keep((f"{fork}#{_ok(_say(world, ben, fork), 201)['number']}", QUOTE))
    assert len(shared.listed()) == 3
    shared.remove(bens)
    path = f"/api/projects/{world.project_id}/memories"
    damaged = world.client.get(path, headers=ben.headers)
    assert (damaged.status_code, damaged.json()["code"]) == (500, "thread_log_invalid")
    # An agent's reading that fails is no use of the memories beside the damaged one.
    read = shared.resources.threads.memories.memories.read_for_turn
    asked = [MemoryId.parse(str(forks["memory_id"])), planted.memory_id]
    with pytest.raises(DmwError) as failed:
        portal.call(read, memory.project_id, memory.owner_user_id, asked)
    assert failed.value.code is ErrorCode.THREAD_LOG_INVALID
    unused = portal.call(stored.find, planted.memory_id)
    assert unused is not None
    assert (unused.state, unused.use_count) == (MemoryState.STALE, 0)


def _review(world: ApiWorld) -> tuple[str, str]:
    """A fictional "Review memories", and the content version that holds it."""
    client, headers = world.client, world.headers
    shown: dict[str, object] = {"memory": {"accepts": ["text"], "required": True}}
    step = _human("Review the memory", shown, {"kind": "review_memory", "input": "memory"})
    edits = [{"operation": "create", "content": step.model_dump(mode="json")}]
    path = f"/api/projects/{world.project_id}/content/change-sets"
    body = {"title": "Fictional review", "edits": edits}
    view = _ok(client.post(path, json=body, headers=headers), 201)
    reviewing = workflow([use("review", _new(view, "step"), start="on_request")]).model_copy(
        update={"purpose": WorkflowPurpose.REVIEW_MEMORIES, "declared_inputs": (_MEMORY_INPUT,)}
    )
    change_set = str(at(view, "change_set", "change_set_id"))
    view, reference = _commit(client, headers, change_set, view, reviewing)
    published = str(at(facts_of(world.thread_body), "bindings", "content_version"))
    return reference, f"{published.partition('@')[0]}@{view['head']}"


@dataclass(frozen=True)
class Proposal:
    """A proposed memory of Ben's and the review step that waits for it in a Run of his."""

    shared: Shared
    memory_id: MemoryId
    run: str
    request: JsonValue

    def body(self) -> dict[str, JsonValue]:
        path = self.shared.path(self.memory_id)
        return _ok(self.shared.world.client.get(path, headers=self.shared.ben.headers))

    def by_route(self, choice: str) -> tuple[int, dict[str, JsonValue]]:
        path = self.shared.path(self.memory_id)
        decided = self.shared.world.client.post(f"{path}/{choice}", headers=self.shared.ben.headers)
        return decided.status_code, decided.json()

    def by_step(self, choice: str) -> tuple[int, dict[str, JsonValue]]:
        answer = {"answers_entry": self.request, "choice": choice, "client_request_id": choice}
        path = f"/threads/{self.run}/human-inputs"
        decided = _post(self.shared.world, self.shared.ben, path, **answer)
        return decided.status_code, decided.json()

    def log(self) -> int:
        path = f"/api/threads/{self.run}/entries?after=0"
        read = self.shared.world.client.get(path, headers=self.shared.ben.headers)
        return len(each(_ok(read), "entries"))


def _waiting(shared: Shared, review: tuple[str, str], memory_id: MemoryId) -> Proposal:
    run = _start(shared.world, shared.ben, review)
    step = {"kind": "step", "step_key": "review", "input_values": {"memory": str(memory_id)}}
    path = f"/threads/{run}/turns"
    asked = _ok(_post(shared.world, shared.ben, path, **step, client_request_id="ask"), 201)
    return Proposal(shared, memory_id, run, asked["number"])


def _proposal(shared: Shared, review: tuple[str, str], *, in_its_run: bool) -> Proposal:
    """An agent's proposal for Ben on a passage of Cleo's Run and one of his own; `in_its_run`:
    the waiting Run is the memory's own, so the memory's route answers its step."""
    portal, memories = shared.world.client.portal, shared.resources.threads.memories.memories
    assert portal is not None
    entries = (shared.entry, shared.own)
    sources = tuple(SourceDraft(ThreadEntryRef.parse(entry), QUOTE) for entry in entries)
    save = partial(
        memories.save_from_turn,
        project_id=ProjectId.parse(shared.world.project_id),
        turn_id=TurnId.generate(),
        host=UserId.parse(shared.ben.user_id),
        draft=MemoryDraft(title="Calendar", note=None, sources=sources),
        reason="Later turns convert dates.",
        replaces=None,
    )
    waiting = _waiting(shared, review, portal.call(save).memory_id)
    if in_its_run:
        portal.call(memories.name_keep_thread, waiting.memory_id, ThreadId.parse(waiting.run))
    return waiting


@pytest.mark.parametrize(
    ("by_step", "in_its_run"),
    [(False, True), (False, False), (True, True)],
    ids=["route to the step", "route alone", "step"],
)
def test_confirming_needs_every_passage_and_discarding_none(
    shared: Shared, *, by_step: bool, in_its_run: bool
) -> None:
    """The two decisions are served as they are taken, by the memory's route, with its review step
    waiting or without, and by that step. A refused one writes nothing; a settled one is given
    back whatever Ben reads since."""
    world, ben = shared.world, shared.ben
    policy = {"personal_memory_policy": "confirm"}
    path = "/api/accounts/users/me/preferences"
    _ok(world.client.patch(path, json=policy, headers=ben.headers))
    review = _review(world)
    kept, dropped = (_proposal(shared, review, in_its_run=in_its_run) for _ in range(2))
    decide, discard = (
        (kept.by_step, dropped.by_step) if by_step else (kept.by_route, dropped.by_route)
    )
    accepted = 201 if by_step else 200

    def served(proposal: Proposal) -> tuple[object, ...]:
        body = proposal.body()
        return body["state"], body["may_confirm"], body["may_discard"]

    shared.grant(OWN_RUNS)
    assert served(kept) == ("proposed", False, True)
    written = kept.log()
    status, refused = decide("confirm")
    assert (status, refused["code"]) == (422, "invalid_value")
    assert refused["details"] == {"reason": "passages_unavailable"}
    assert (served(kept), kept.log()) == (("proposed", False, True), written)
    assert discard("discard")[0] == accepted
    assert served(dropped) == ("discarded", False, False)

    shared.grant(EVERY_RUN)
    assert served(kept) == ("proposed", True, True)
    status, confirmed = decide("confirm")
    assert (status, served(kept)) == (accepted, ("active", False, False)), confirmed

    shared.grant(OWN_RUNS)
    written = kept.log()
    status, repeated = decide("confirm")
    if by_step:
        assert (status, repeated["number"]) == (201, confirmed["number"])
        assert _waiting(shared, review, kept.memory_id).by_step("confirm")[0] == 201
    else:
        assert (status, repeated["code"]) == (409, "illegal_state_transition")
    assert (served(kept), kept.log()) == (("active", False, False), written)


def test_an_agent_reads_the_passages_the_person_it_works_for_may_read(shared: Shared) -> None:
    """`read_memories` in a turn of Ben's Run; a reading is use, whatever it could show."""
    kept = shared.keep((shared.entry, QUOTE), (shared.own, QUOTE))
    run, memory_id = _start(shared.world, shared.ben), str(kept["memory_id"])
    bens = replace(_online(shared.world, shared.ben), thread_body={"thread_id": run})
    _ok(_say(bens, shared.ben, run), 201)
    own = {"entry": shared.own, "thread_title": BENS, "text": QUOTE}
    with connected_connector(bens) as connector:
        start = _started_turn(bens, connector)
        accept_turn(connector, start)
        for reads, (granted, title, text) in enumerate(
            ((EVERY_RUN, CLEOS, QUOTE), (OWN_RUNS, None, None), (EVERY_RUN, CLEOS, QUOTE)), 1
        ):
            shared.grant(granted)
            asked: dict[str, JsonValue] = {"memory_ids": [memory_id, memory_id]}
            read = _tool(bens, str(at(start, "mcp", "token")), "read_memories", asked)
            (card,) = each(read, "structuredContent", "memories")
            assert card == {
                "memory_id": memory_id,
                "title": "Calendar",
                "note": "Mine",
                "sources": [{"entry": shared.entry, "thread_title": title, "text": text}, own],
            }
            assert at(shared.listed()[0], "use_count") == reads


def test_an_offer_has_no_title_for_who_cannot_read_its_run(shared: Shared) -> None:
    """The offer itself stays: who made it, until when, and declining it."""
    path = f"/threads/{shared.run}/host-offers"
    offered = _ok(_post(shared.world, shared.cleo, path, to_user=shared.ben.user_id), 201)
    (readable,) = shared.offers()
    assert (at(readable, "thread_title"), at(readable, "from_display_name")) == (
        CLEOS,
        "Cleo Fictional",
    )
    assert at(readable, "expires_at") == offered["expires_at"]
    assert isinstance(readable, dict)

    shared.grant(OWN_RUNS)
    assert shared.offers() == [{**readable, "thread_title": None}]
    shared.grant(EVERY_RUN)
    assert shared.offers() == [readable]

    shared.grant(OWN_RUNS)
    _ok(_post(shared.world, shared.ben, f"/host-offers/{offered['offer_id']}/decline"))
    assert shared.offers() == []


def test_a_request_to_a_former_host_tells_nothing_of_a_run_they_cannot_read(
    shared: Shared, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ben hosts Cleo's Run, Eve asks him for the role, and Fay takes it at his offer: he neither
    started, hosts nor wrote in the Run Eve's request is about. Module A's refusal of Eve, which
    names what the Run's Workflow needs, is stubbed: a free Run needs nothing."""

    async def refused(*_: object) -> dict[str, JsonValue]:
        return {"action": "make_release", "refusal": "missing_permission"}

    monkeypatch.setattr(RunAdmission, "host_refusal", refused)
    world, ben, run = shared.world, shared.ben, shared.run
    eve, fay = (Member(world, name, CONTRIBUTORS) for name in ("Eve", "Fay"))
    _hand_over(replace(world, headers=shared.cleo.headers), run, ben)
    eves, fays = _online(world, eve), _online(world, fay)
    with connected_connector(eves):
        asked = {"connector_id": eves.connector_id}
        _ok(_post(world, eve, f"/threads/{run}/host-requests", **asked), 201)
    offered = _ok(_post(world, ben, f"/threads/{run}/host-offers", to_user=fay.user_id), 201)
    thread = _ok(world.client.get(f"/api/threads/{run}", headers=ben.headers))
    with connected_connector(fays):
        taken = {"expected_last_entry_number": through_entry(thread)}
        path = f"/host-offers/{offered['offer_id']}/accept"
        _ok(_post(world, fay, path, connector_id=fays.connector_id, **taken))

    (readable,) = shared.offers()
    assert (at(readable, "state"), at(readable, "thread_title")) == ("requested", CLEOS)
    assert at(readable, "taker_refusal", "action") == "make_release"
    assert isinstance(readable, dict)
    shared.grant(OWN_RUNS)
    assert shared.offers() == [{**readable, "thread_title": None, "taker_refusal": None}]
