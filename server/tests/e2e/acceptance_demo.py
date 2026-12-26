"""The acceptance script's project and plumbing (`acceptance_script.py`, and the seeded
Workflows' runs in `test_seeded_workflows.py`): the seeded example of the v1 workflow as
processes (`seed/processes`) in a new project, Runs on its entry, the fake connector's turns,
a person's answers and the Run's entries, over the API. Fictional seed, people and texts only."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from starlette.websockets import WebSocketDisconnect

from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.review_reads import (
    WITHOUT_BLOCKS,
    nested_value,
    review_path,
    unchecked_questions_acknowledgement,
)
from tests.api.draft_support import draft_tool
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import _ok, message, receive_until
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each, facts_of, step_progress
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

PROJECT: Final = "Fictional demo"
SETTLE_SECONDS: Final = 400
"""One wait, which ends as soon as something arrives. Above the slowest passed run of a whole test
of test_library_authoring_runs.py, 354 s on a loaded gate host (bff2da56, 19 Dec 2026; median 36 s
of 2674 runs), and below the gate's 1500 s for a test, so a wait for nothing ends here first, by
name. 30 s ran out on two tests' built-in steps (a564294b, 26 Dec 2026)."""
ENTRY: Final = "V12/0001"
"""Ortwin Fabelmann's entry, whose own words name his diocese."""


@dataclass
class Demo:
    """The seeded project: its administrator Ada (`world`'s, with her paired fake connector),
    her seeding client, and the entry the modelling Runs work on."""

    world: ApiWorld
    api: DmwApiClient
    project_id: str
    corpus_version: str
    entry: str
    sessions: dict[str, str] = field(default_factory=dict)
    """The MCP token of each agent session the fake connector holds, by session key: only the
    turn that opens a session carries it (`TurnSender._session_access`)."""

    def next_start(
        self, connector: WebSocketTestSession, thread_id: str | None = None
    ) -> dict[str, JsonValue]:
        """The connector's next turn, whose session's MCP token it keeps. The server closes a
        connector that stays silent (the hub's heartbeat bound), so a start that never comes
        ends the wait; with `thread_id`, the failure names that Run's last entries."""
        try:
            start = as_object(receive_until(connector, "turn.start")["payload"])
        except WebSocketDisconnect as closed:
            if thread_id is None:
                raise
            message = f"no turn started; the Run's last entries: {_last(self, thread_id)}"
            raise AssertionError(message) from closed
        if (access := start.get("mcp")) is not None:
            self.sessions[str(at(start, "agent_session", "key"))] = str(at(access, "token"))
        return start

    def token(self, start: dict[str, JsonValue]) -> str:
        """The MCP token of the turn's agent session."""
        return self.sessions[str(at(start, "agent_session", "key"))]

    def reference(self, item_id: str) -> str:
        """An item's version in the project's latest model version."""
        found = self.api.item_reference(self.project_id, item_id)
        assert found is not None, item_id
        return found

    def latest(self) -> str:
        return self.api.project_content(self.project_id).latest_version

    def get(self, path: str) -> dict[str, JsonValue]:
        return _ok(self.world.client.get(f"/api{path}", headers=self.world.headers))

    def post(self, path: str, body: JsonValue, status: int = 201) -> dict[str, JsonValue]:
        sent = self.world.client.post(f"/api{path}", json=body, headers=self.world.headers)
        return _ok(sent, status)


def seed_demo(world: ApiWorld) -> Demo:
    """Script step 1: `dmw-seed-processes` proposes and merges the seed in a new project."""
    api = DmwApiClient(TestClientTransport(world.client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    report = seed_processes(api, read_process_seed(SEED_DIRECTORY), project_name=PROJECT, user=user)
    assert report.corpus is not None
    corpus = report.corpus
    commit = corpus.corpus_version.split("@")[1]
    listing = _ok(
        world.client.get(
            f"/api/corpora/{corpus.corpus_id}/versions/{commit}/documents", headers=world.headers
        )
    )
    (entry,) = (
        str(at(document, "reference"))
        for document in each(listing, "documents")
        if at(document, "key") == ENTRY
    )
    return Demo(world, api, report.project_id, corpus.corpus_version, entry)


def start_run(
    demo: Demo,
    workflow: str,
    title: str,
    input_values: dict[str, JsonValue] | None = None,
    *,
    on_entry: bool = True,
) -> str:
    """A Run of the Workflow version on the entry and the latest merged model version, run by
    Ada's fake agent, with the start's `input_values`; its ID. Not `on_entry`, it binds no
    corpus and no subject, as the web's new process schema starts."""
    started = demo.post(
        f"/projects/{demo.project_id}/threads",
        {
            "title": title,
            "workflow": workflow,
            "bindings": {
                "content_version": demo.latest(),
                "corpus_version": demo.corpus_version if on_entry else None,
                "subject": demo.entry if on_entry else None,
            },
            "settings": facts_of(demo.world.thread_body)["settings"],
            "client_request_id": "start-" + re.sub(r"[^A-Za-z0-9]+", "-", title),
            "input_values": input_values or {},
        },
    )
    return str(started["thread_id"])


def go_live(demo: Demo, thread_id: str) -> None:
    """The host puts the Run live on her PC."""
    demo.post(f"/threads/{thread_id}/attach", {"connector_id": demo.world.connector_id}, status=200)


def attach(demo: Demo, thread_id: str, connector: WebSocketTestSession) -> dict[str, JsonValue]:
    """The host puts the Run live on her PC; its first turn's start."""
    go_live(demo, thread_id)
    return demo.next_start(connector)


def run_step(demo: Demo, thread_id: str, step_key: str) -> None:
    """The host starts a step that starts only when asked (`start: on_request`, or a due step
    in a fork, T-10)."""
    demo.post(
        f"/threads/{thread_id}/turns",
        {"kind": "step", "step_key": step_key, "client_request_id": f"{step_key}-{thread_id}"},
    )


def run_when_due(demo: Demo, thread_id: str, step_key: str) -> None:
    """The host runs a step that starts only when asked once it is due: the steps before it
    have finished, a built-in one on the server too, so no turn holds the Run."""

    def due() -> list[str]:
        progress = step_progress(demo.get(f"/threads/{thread_id}")).get(step_key)
        return ["due"] if progress == "due" else []

    eventually(due, demo, thread_id)
    run_step(demo, thread_id, step_key)


def answer(demo: Demo, thread_id: str, step_key: str, **response: JsonValue) -> int:
    """A participant answers the person step `step_key` once it waits, with what its response
    asks (`comment`, `choice`, `result`, `review` or `memory`); the answer's entry. The runner
    asks a person step after it has acknowledged the turn before, so it may open just after the
    ack."""
    step = waiting_step(demo, thread_id)
    assert at(step, "step_key") == step_key, step
    answered = demo.post(
        f"/threads/{thread_id}/human-inputs",
        {
            "answers_entry": step["request_entry"],
            **response,
            "client_request_id": f"{step_key}-{thread_id}",
        },
    )
    return int(str(answered["number"]))


def waiting_step(demo: Demo, thread_id: str) -> dict[str, JsonValue]:
    """The person step the Run waits for, once it waits for one."""

    def waiting() -> list[dict[str, JsonValue]]:
        step = at(demo.get(f"/threads/{thread_id}"), "facts", "projection", "open_human_step")
        return [] if step is None else [as_object(step)]

    (step,) = eventually(waiting, demo, thread_id)
    return step


def renewed_step(demo: Demo, thread_id: str, request_entry: object) -> dict[str, JsonValue]:
    """The person step the Run waits for once it asks again after request `request_entry`: a
    review renewed after a talk, once the steps the talk reran have run."""

    def renewed() -> list[dict[str, JsonValue]]:
        step = at(demo.get(f"/threads/{thread_id}"), "facts", "projection", "open_human_step")
        if step is None or at(step, "request_entry") == request_entry:
            return []
        return [as_object(step)]

    (step,) = eventually(renewed, demo, thread_id)
    return step


def person_request(demo: Demo, thread_id: str, step_key: str) -> dict[str, JsonValue]:
    """The request of the person step `step_key` the Run waits for: what it shows the person."""
    step = waiting_step(demo, thread_id)
    assert at(step, "step_key") == step_key, step
    return payload_of(demo, thread_id, step["request_entry"])


def merge_in_review(
    demo: Demo,
    thread_id: str,
    change_set_id: str,
    reason: str,
    step_key: str = "review",
    *,
    unchecked_questions: bool = False,
) -> int:
    """A curator asks, in the Run's review step, to merge the head of the change set she
    reviewed (ADR-0026-D2, FR-VERSION-3: with her reason); the answer's entry. With
    `unchecked_questions` she acknowledges the questions the change brings that check nothing
    yet (D-2), which must be all that is open (`unchecked_questions_acknowledgement`)."""
    head = str(demo.api.review(change_set_id).review.head)
    decision: dict[str, JsonValue] = {"decision": "merge", "reviewed_head": head}
    if unchecked_questions:
        seen = demo.api.json("GET", review_path(change_set_id), query=WITHOUT_BLOCKS)
        acknowledged = unchecked_questions_acknowledgement(seen)
        open_findings = nested_value(seen, "open_findings")
        assert acknowledged is not None, f"only unchecked questions may be open: {open_findings}"
        decision["acknowledgement"] = acknowledged
    return answer(demo, thread_id, step_key, review=decision, comment=reason)


def call(
    demo: Demo, start: dict[str, JsonValue], tool: str, arguments: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """One MCP tool call of the turn's agent, with its session's token; its result."""
    result = _tool(demo.world, demo.token(start), tool, arguments)
    assert result["isError"] is False, result
    return as_object(result["structuredContent"])


def submit_draft(
    demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue], text: str
) -> dict[str, JsonValue]:
    """The turn's agent submits its draft file `text` (threads.md T-3b); the result."""
    result = draft_tool(demo.world, connector, demo.token(start), "submit_instance_data", text)
    assert result["isError"] is False, result
    return as_object(result["structuredContent"])


def finish_agent(connector: WebSocketTestSession, start: dict[str, JsonValue], answer: str) -> None:
    connector.send_text(
        message("turn.finished", finished_payload(str(start["turn_id"]), answer=answer))
    )
    receive_until(connector, "turn.finished.ack")


def merge(demo: Demo, change_set_id: str, reason: str) -> None:
    """A curator merges the head she reviewed (FR-VERSION-3: with her reason)."""
    demo.api.merge(change_set_id, demo.api.review(change_set_id).review.head, reason)


def entries(demo: Demo, thread_id: str) -> list[dict[str, JsonValue]]:
    listed = demo.get(f"/threads/{thread_id}/entries")
    return [as_object(entry) for entry in each(listed, "entries")]


def payload_of(demo: Demo, thread_id: str, number: object) -> dict[str, JsonValue]:
    """The payload of the Run's entry `number`."""
    (found,) = (entry for entry in entries(demo, thread_id) if entry["number"] == number)
    return as_object(found["payload"])


def payloads(demo: Demo, thread_id: str, kind: str) -> list[dict[str, JsonValue]]:
    """The Run's entry payloads of one kind, in order."""
    found = (as_object(entry["payload"]) for entry in entries(demo, thread_id))
    return [payload for payload in found if payload["kind"] == kind]


def last_result(demo: Demo, thread_id: str) -> JsonValue:
    """The Run's last step result."""
    results = [
        payload["output"]
        for payload in payloads(demo, thread_id, "step_output")
        if payload["part"] == "result"
    ]
    return results[-1]


def proposed_change_set(demo: Demo, thread_id: str) -> str:
    """The change set the Run's last proposing step opened."""
    change_sets = [
        output
        for payload in payloads(demo, thread_id, "step_output")
        if isinstance(output := payload["output"], dict) and "change_set_id" in output
    ]
    return str(change_sets[-1]["change_set_id"])


def step_outputs(demo: Demo, thread_id: str, step_key: str) -> dict[str, dict[str, JsonValue]]:
    """What the last turn of step `step_key` made, by output part (`result`, or a tool's
    output names), once it has recorded any; a tool turn's once it has finished, since it
    records its outputs one entry at a time before its `tool_turn_finished`."""

    def made() -> list[dict[str, dict[str, JsonValue]]]:
        found = [as_object(entry["payload"]) for entry in entries(demo, thread_id)]
        turns = [
            (payload["turn_id"], payload["kind"])
            for payload in found
            if payload["kind"] in {"turn_requested", "tool_turn_requested"}
            and payload.get("step_key") == step_key
        ]
        if not turns:
            return []
        turn, requested_as = turns[-1]
        finished = {
            payload["turn_id"] for payload in found if payload["kind"] == "tool_turn_finished"
        }
        if requested_as == "tool_turn_requested" and turn not in finished:
            return []
        parts = {
            str(payload["part"]): as_object(payload["output"])
            for payload in found
            if payload["kind"] == "step_output" and payload["turn_id"] == turn
        }
        return [parts] if parts else []

    return eventually(made, demo, thread_id)[-1]


def requested(demo: Demo, thread_id: str, kind: str, step_key: str) -> dict[str, JsonValue]:
    """The last request of one kind (`turn_requested`, `tool_turn_requested`,
    `human_step_requested`) for step `step_key`."""
    return [p for p in payloads(demo, thread_id, kind) if p.get("step_key") == step_key][-1]


def person_stops(demo: Demo, thread_id: str) -> set[str]:
    """The steps at which the Run asked a person."""
    return {str(at(p, "step_key")) for p in payloads(demo, thread_id, "human_step_requested")}


def shown_inputs(demo: Demo, thread_id: str, step_key: str) -> set[str]:
    """The inputs the last request of person step `step_key` showed with an output: a request
    lists every slot the step declares, an unbound one without the entry it read. It waits for
    the request, which the server writes after the steps before it have run."""

    def asked() -> list[dict[str, JsonValue]]:
        found = payloads(demo, thread_id, "human_step_requested")
        return [request for request in found if request.get("step_key") == step_key]

    request = eventually(asked, demo, thread_id)[-1]
    return {
        str(at(shown, "slot"))
        for shown in each(request, "inputs")
        if as_object(shown).get("from_entry") is not None
    }


def input_text(request: dict[str, JsonValue]) -> str:
    """The text an agent turn's request gave the agent: its input parts' texts, in order."""
    return "\n".join(str(at(part, "text")) for part in each(request, "input"))


def inputs_read(request: dict[str, JsonValue]) -> dict[str, list[object]]:
    """What a turn request's inputs read, by input (invariant 2, NFR-16)."""
    return {
        str(at(use, "input")): each(use, "references_read")
        for use in each(request, "versions_used", "inputs")
    }


def item_made(demo: Demo, change: object) -> dict[str, JsonValue]:
    """The item version a change set's change made."""
    return demo.get(f"/content/items/{at(change, 'new')}")


def text_at(text: str, span: object, side: str) -> str:
    """The text a source map span covers: its `start`/`end` (`side` "") in the written-out
    text, or its `original_start`/`original_end` in the original."""
    start, end = at(span, f"{side}start"), at(span, f"{side}end")
    assert isinstance(start, int)
    assert isinstance(end, int)
    return text[start:end]


def proposed_from(demo: Demo, thread_id: str, entry: int) -> list[dict[str, JsonValue]]:
    """The open change sets saved from the Run's entry `entry` (their origin, R-8), as their
    reviews show them, once there are any."""

    def found() -> list[dict[str, JsonValue]]:
        views = (
            demo.get(f"/content/change-sets/{change_set.change_set_id}")
            for change_set in demo.api.change_sets(demo.project_id, state="open")
        )
        origin = f"{thread_id}#{entry}"
        return [
            view for view in views if each(view, "change_set", "origin_thread_entries") == [origin]
        ]

    return eventually(found, demo, thread_id)


def completed(demo: Demo, thread_id: str) -> dict[str, JsonValue]:
    """The Run's completion, which the runner records once every step is done or skipped
    (T-7). Wait for it before the fake connector closes: the hub advances the Run after its
    `turn.finished.ack`, in that connection's handler, which closing the socket cancels."""

    def events() -> list[dict[str, JsonValue]]:
        found = payloads(demo, thread_id, "workflow_event")
        return [event for event in found if event["event"] == "completed"]

    (event,) = eventually(events, demo, thread_id)
    return event


def eventually[T](read: Callable[[], list[T]], demo: Demo, thread_id: str) -> list[T]:
    """What `read` finds in the Run once it finds anything: the runner advances a Run after it
    has acknowledged the turn before, so what follows a turn may land just after the ack."""
    deadline = time.monotonic() + SETTLE_SECONDS
    while not (found := read()) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert found, f"nothing arrived in time; the Run's last entries: {_last(demo, thread_id)}"
    return found


def _last(demo: Demo, thread_id: str) -> str:
    """The gist of the Run's last entries and its steps' progress, for a failure's message."""
    keys = ("kind", "step_key", "event", "outcome", "problem")
    last = (as_object(entry["payload"]) for entry in entries(demo, thread_id)[-8:])
    gist = [{key: payload.get(key) for key in keys} for payload in last]
    return f"{gist}; steps: {step_progress(demo.get(f'/threads/{thread_id}'))}"


def as_object(value: object) -> dict[str, JsonValue]:
    assert isinstance(value, dict)
    return value
