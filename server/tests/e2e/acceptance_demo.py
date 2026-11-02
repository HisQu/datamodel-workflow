"""The acceptance script's project and plumbing (`acceptance_script.py`): the seeded example of
the v1 workflow as processes (`seed/processes`) in a new project, Runs on its entry, the fake
connector's turns and the Run's entries, over the API. Fictional seed, people and texts only."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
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
SETTLE_SECONDS: Final = 30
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

    def next_start(self, connector: WebSocketTestSession) -> dict[str, JsonValue]:
        """The connector's next turn, whose session's MCP token it keeps."""
        start = as_object(receive_until(connector, "turn.start")["payload"])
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


def start_run(demo: Demo, workflow: str, title: str) -> str:
    """A Run of the Workflow version on the entry and the latest merged model version, run by
    Ada's fake agent; its ID."""
    started = demo.post(
        f"/projects/{demo.project_id}/threads",
        {
            "title": title,
            "workflow": workflow,
            "bindings": {
                "content_version": demo.latest(),
                "corpus_version": demo.corpus_version,
                "subject": demo.entry,
            },
            "settings": facts_of(demo.world.thread_body)["settings"],
            "client_request_id": "start-" + re.sub(r"[^A-Za-z0-9]+", "-", title),
        },
    )
    return str(started["thread_id"])


def attach(demo: Demo, thread_id: str, connector: WebSocketTestSession) -> dict[str, JsonValue]:
    """The host puts the Run live on her PC; its first turn's start."""
    demo.post(f"/threads/{thread_id}/attach", {"connector_id": demo.world.connector_id}, status=200)
    return demo.next_start(connector)


def call(
    demo: Demo, start: dict[str, JsonValue], tool: str, arguments: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """One MCP tool call of the turn's agent, with its session's token; its result."""
    result = _tool(demo.world, demo.token(start), tool, arguments)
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
