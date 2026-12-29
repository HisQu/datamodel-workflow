"""A write that names an entry of a Run asks first whether its actor reads that Run
(`RunVisibility`): keeping a memory by the route, by the "Keep a memory" step and by an agent's
`save_memory`, that step's `origin`, a message's mention, and a batch from a reviewed plan.
Spec: memory.md MEM-2, "Who may"; threads.md T-13; workflows.md, As built: E-1..E-6.
Fictional people and texts only."""

from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final
from uuid import uuid4

import pytest

from dmw.accounts import SystemGroup
from dmw.content.public.process import WorkflowPurpose
from dmw.kernel.json_forms import compact_json_text
from dmw.threads.memories import MEMORY_REPLY_TOOLS
from tests.api.routes.threads.test_run_visibility_routes import _fork, _hand_over
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.run_members import Member, switch_off
from tests.api.threads_setup import (
    ApiWorld,
    _commit,
    _ok,
    accept_turn,
    connected_connector,
    pair_connector,
)
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import ANNOTATION_PROMPT
from tests.threads.memories.test_memory_threads import _PASSAGES_INPUT, _human
from tests.threads.process_support import tool_step, use, workflow

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from httpx2 import Response
    from pydantic import JsonValue

    from dmw.content.public.process import StepContent, WorkflowContent

    type Answer = tuple[int, str]
    type Ask = Callable[[str, str], Answer]
    """The write's answer for an entry reference and a quote from that entry."""
    type Write = Callable[["Cast", Member], Iterator[Ask]]

pytest_plugins = ("tests.api.routes.threads.test_run_visibility_routes",)  # its `world`
pytestmark = pytest.mark.mongo_integration

NEVER: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a"  # no Run ever had this ID
PASSAGE: Final = "Dates before 1582 follow the Julian calendar in this fictional register."
QUOTE: Final = "follow the Julian calendar"


@dataclass(frozen=True)
class Cast:
    """One Run and who stands how to it. All are Contributors; the curator also holds See others'
    Runs through the Curators, so it stays theirs when the Contributors lose it."""

    world: ApiWorld
    keep: tuple[str, str]  # the "Keep a memory" Workflow and its content version
    run: str
    fork: str
    """The stranger's own fork of the Run, from when they read it: it holds the Run's entry 1."""
    cases: tuple[tuple[object, str], ...]
    """Entry and quote: a passage; a quote it lacks; another kind; a missing one; the plan."""
    stranger: Member
    readers: tuple[Member, ...]
    """The Run's starter, a writer in it, its host, and the curator."""

    def answers(self, ask: Ask, run: str) -> list[Answer]:
        return [ask(f"{run}#{number}", quote) for number, quote in self.cases]


def _post(world: ApiWorld, member: Member, path: str, **body: object) -> Response:
    return world.client.post(f"/api{path}", json=body, headers=member.headers)


def _answer(status: int, body: dict[str, JsonValue], reference: str) -> Answer:
    """What a person is told, apart from the reference they sent and the request's own names."""
    told = {key: value for key, value in body.items() if key not in {"request_id", "instance"}}
    text = compact_json_text(told).replace(reference, "<entry>")
    return status, text.replace(reference.partition("#")[0], "<run>")


def _online(world: ApiWorld, member: Member) -> ApiWorld:
    """The world as the member uses it, with a connector of their own."""
    connector, key = pair_connector(world.client, member.headers)
    return replace(world, headers=member.headers, connector_id=connector, private_key=key)


def _start(world: ApiWorld, member: Member, followed: tuple[str, str] | None = None) -> str:
    """A Run of the member's own: free, or following a Workflow of a content version."""
    facts = facts_of(world.thread_body)
    bindings, settings = facts["bindings"], facts["settings"]
    assert isinstance(bindings, dict)
    assert isinstance(settings, dict)
    workflow, version = followed or (None, bindings["content_version"])
    tools = {"dmw": list(MEMORY_REPLY_TOOLS), "skill_servers": [], "agent_skills": []}
    started = _post(
        world,
        member,
        f"/projects/{world.project_id}/threads",
        title="A fictional Run",
        workflow=workflow,
        bindings={**bindings, "subject": None, "content_version": version},
        settings={**settings, "reply_tools": tools},
        client_request_id=uuid4().hex,
    )
    return str(_ok(started, 201)["thread_id"])


def _say(world: ApiWorld, member: Member, run: str, *mentions: JsonValue) -> Response:
    path, key = f"/threads/{run}/messages", uuid4().hex
    return _post(world, member, path, text=PASSAGE, mentions=mentions, client_message_id=key)


def _publish(world: ApiWorld) -> tuple[tuple[str, str], tuple[str, str]]:
    """Two Workflows in one content version: plan batches and confirm the plan; keep a memory."""
    client, headers = world.client, world.headers
    first = {"operation": "create", "content": ANNOTATION_PROMPT.model_dump(mode="json")}
    path = f"/api/projects/{world.project_id}/content/change-sets"
    body = {"title": "Fictional Workflows", "edits": [first]}
    view = _ok(client.post(path, json=body, headers=headers), 201)
    change_set = str(at(view, "change_set", "change_set_id"))

    def add(content: StepContent | WorkflowContent) -> str:
        nonlocal view
        view, reference = _commit(client, headers, change_set, view, content)
        return reference

    selector: JsonValue = {"kind": "source_scope", "version": 1, "scope": {"corpus": "bound"}}
    units: JsonValue = {"units": {"source": "selector", "selector": selector}}
    planner = add(tool_step("builtin:plan_batches@1", inputs=units))
    shown: dict[str, object] = {"plan": {"accepts": ["item"], "required": True}}
    review: dict[str, object] = {"kind": "review_output", "input": "plan", "comment": "optional"}
    confirm = add(_human("Confirm the plan", shown, review))
    text = {"accepts": ["text"], "required": True}
    given: dict[str, object] = {"passages": text, "origin": {**text, "required": False}}
    keep = add(_human("Keep passages", given, {"kind": "keep_memory", "origin": "origin"}))
    plan: JsonValue = {"plan": {"from_step": "plan", "part": "plan"}}
    planned = add(workflow([use("plan", planner), use("review", confirm, plan)]))
    keeping = {"purpose": WorkflowPurpose.KEEP_MEMORY, "declared_inputs": (_PASSAGES_INPUT,)}
    named = workflow([use("keep", keep, start="on_request")]).model_copy(update={"name": "Keep"})
    kept = add(named.model_copy(update=keeping))
    published = str(at(facts_of(world.thread_body), "bindings", "content_version"))
    version = f"{published.partition('@')[0]}@{view['head']}"
    return (planned, version), (kept, version)


def _confirmed(world: ApiWorld, host: Member, run: str) -> object:
    """The entry with which the Run's host confirms the plan its first step made."""
    deadline, path = time.monotonic() + 30, f"/threads/{run}"
    made: dict[object, object] = {}
    while "human_step_requested" not in made:
        assert time.monotonic() < deadline, "the plan never reached its review"
        time.sleep(0.05)
        log = _ok(world.client.get(f"/api{path}/entries?after=0", headers=host.headers))
        made = {at(entry, "payload", "kind"): entry for entry in each(log, "entries")}
    asked, output = made["human_step_requested"], at(made["step_output"], "payload", "output")
    answer = {"answers_entry": at(asked, "number"), "result": output, "client_request_id": "plan"}
    return _ok(_post(world, host, f"{path}/human-inputs", **answer), 201)["number"]


@pytest.fixture
def cast(world: ApiWorld) -> Cast:
    """Cleo starts the Run and confirms its plan, Eve writes the passage, Fay takes it over."""
    contributors, curators = SystemGroup.CONTRIBUTORS, SystemGroup.CURATORS
    bea, cleo, eve, fay = (Member(world, n, contributors) for n in ("Bea", "Cleo", "Eve", "Fay"))
    dan = Member(world, "Dan", contributors, curators)
    planning, keep = _publish(world)
    cleos, run = _online(world, cleo), _start(world, cleo, planning)
    with connected_connector(cleos):
        _ok(_post(world, cleo, f"/threads/{run}/attach", connector_id=cleos.connector_id))
        passage = _ok(_say(world, eve, run), 201)["number"]
        plan = _confirmed(world, cleo, run)
    _hand_over(cleos, run, fay)
    fork = _fork(world, bea.headers, "Fictional fork", run)
    lacking = (passage, "follow no calendar")
    cases = ((passage, QUOTE), lacking, (1, QUOTE), (999, QUOTE), (plan, QUOTE))
    return Cast(world, keep, run, fork, cases, stranger=bea, readers=(cleo, eve, fay, dan))


def _memory(reference: str, quote: str) -> dict[str, JsonValue]:
    return {"title": "Fictional calendar", "sources": [{"entry": reference, "quote": quote}]}


def _by_route(cast: Cast, member: Member) -> Iterator[Ask]:
    def ask(reference: str, quote: str) -> Answer:
        path = f"/projects/{cast.world.project_id}/memories"
        kept = _post(cast.world, member, path, **_memory(reference, quote))
        return _answer(kept.status_code, kept.json(), reference)

    yield ask


def _in_a_step(
    cast: Cast, member: Member, memory: dict[str, JsonValue], sent: str, **origin: str
) -> Answer:
    """The memory as the answer of a new "Keep a memory" Run's step."""
    world, path = cast.world, f"/threads/{_start(cast.world, member, cast.keep)}"
    step = {"kind": "step", "step_key": "keep", "input_values": {"passages": QUOTE, **origin}}
    asked = _ok(_post(world, member, f"{path}/turns", **step, client_request_id="ask"), 201)
    answer = {"answers_entry": asked["number"], "memory": memory, "client_request_id": "keep"}
    kept = _post(world, member, f"{path}/human-inputs", **answer)
    return _answer(kept.status_code, kept.json(), sent)


def _by_step(cast: Cast, member: Member) -> Iterator[Ask]:
    yield lambda reference, quote: _in_a_step(cast, member, _memory(reference, quote), reference)


def _as_origin(cast: Cast, member: Member) -> Iterator[Ask]:
    """The Run as the step's `origin`, for a passage of the member's own."""
    run = _start(cast.world, member)
    own = _memory(f"{run}#{_ok(_say(cast.world, member, run), 201)['number']}", QUOTE)

    def ask(reference: str, _quote: str) -> Answer:
        return _in_a_step(cast, member, own, reference, origin=reference.partition("#")[0])

    yield ask


def _by_agent(cast: Cast, member: Member) -> Iterator[Ask]:
    """`save_memory` in a turn of the member's own Run, which the member hosts."""
    run = _start(cast.world, member)
    theirs = replace(_online(cast.world, member), thread_body={"thread_id": run})
    path = "/api/accounts/users/me/preferences"
    _ok(theirs.client.patch(path, json={"personal_memory_policy": "keep"}, headers=member.headers))
    _ok(_say(theirs, member, run), 201)
    with connected_connector(theirs) as connector:
        start = _started_turn(theirs, connector)
        accept_turn(connector, start)
        token = str(at(start, "mcp", "token"))

        def ask(reference: str, quote: str) -> Answer:
            memory = {**_memory(reference, quote), "reason": "Later turns convert dates."}
            saved = _tool(theirs, token, "save_memory", memory)
            if saved["isError"] is False:
                return 201, "saved"
            problem = at(saved, "structuredContent", "problem")
            assert isinstance(problem, dict)
            return _answer(int(str(problem["status"])), problem, reference)

        yield ask


def _by_mention(cast: Cast, member: Member) -> Iterator[Ask]:
    run = _start(cast.world, member)

    def ask(reference: str, _quote: str) -> Answer:
        said = _say(cast.world, member, run, {"kind": "entry", "entry": reference})
        return _answer(said.status_code, said.json(), reference)

    yield ask


def _by_batch(cast: Cast, member: Member) -> Iterator[Ask]:
    theirs, facts = _online(cast.world, member), facts_of(cast.world.thread_body)
    changes, (keeping, version) = {"mode": "per_item"}, cast.keep

    def ask(reference: str, _quote: str) -> Answer:
        planned = _post(
            theirs,
            member,
            f"/projects/{theirs.project_id}/batches",
            title="Fictional batch",
            workflow=keeping,
            content_version=version,
            corpus_version=at(facts, "bindings", "corpus_version"),
            source={"kind": "plan", "reference": reference},
            settings={"concurrency": 1, "human_steps": "queue", "change_sets": changes},
            thread_settings=facts["settings"],
            connector_id=theirs.connector_id,
            client_request_id=uuid4().hex,
        )
        return _answer(planned.status_code, planned.json(), reference)

    with connected_connector(theirs):
        yield ask


@pytest.mark.parametrize(
    ("write", "refused", "read"),
    [
        pytest.param(_by_route, 404, [201, 422, 422, 404, 422], id="memory by the route"),
        pytest.param(_by_step, 404, [201, 422, 422, 404, 422], id="memory by the step"),
        pytest.param(_by_agent, 404, [201, 422, 422, 404, 422], id="memory by the agent"),
        pytest.param(_as_origin, 422, [201, 201, 201, 201, 201], id="origin of the step"),
        pytest.param(_by_mention, 404, [201, 201, 201, 404, 201], id="mention"),
        pytest.param(_by_batch, 422, [422, 422, 422, 422, 201], id="batch from a plan"),
    ],
)
def test_a_write_answers_for_a_run_its_actor_may_not_read_as_for_one_that_never_was(
    cast: Cast, write: Write, refused: int, read: list[int]
) -> None:
    """Whoever may not read the Run gets one answer whatever entry and quote they name, `refused`
    as for an ID that never was, and that follows See others' Runs as it is taken away and given
    back; an entry their own fork inherited stays theirs by the fork. The Run's starter, a writer
    in it, its host and a member with See others' Runs get `read`, a status for each case."""
    group, granted = SystemGroup.CONTRIBUTORS, ("view", "propose")
    with contextmanager(write)(cast, cast.stranger) as ask:
        never = cast.answers(ask, NEVER)
        assert (len(set(never)), never[0][0]) == (1, refused), never
        assert [status for status, _ in cast.answers(ask, cast.run)] == read
        switch_off(cast.world, group, *granted)
        assert cast.answers(ask, cast.run) == never
        own = ask(f"{cast.fork}#1", QUOTE)
        assert (own[0], own == never[0]) == (read[2], False)
        switch_off(cast.world, group, *granted, "see_others_runs")
        assert [status for status, _ in cast.answers(ask, cast.run)] == read
    switch_off(cast.world, group, *granted)
    for reader in cast.readers:
        with contextmanager(write)(cast, reader) as ask:
            assert [status for status, _ in cast.answers(ask, cast.run)] == read
