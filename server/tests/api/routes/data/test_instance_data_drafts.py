"""Spec (threads.md T-3b): an agent step's instance data is a draft file on the host's PC.
The turn names its draft; `check_instance_data` runs the submission's own check on it and
names each problem by line, recording nothing; `submit_instance_data` records the draft's
statements and the call records the draft's digest, never its text; the step after it
reads the output from the log, however large, since a built-in crosses no frame; and the
output is the step's extraction result that the accept step reads (K-3). MongoDB;
the fake connector answers `draft.read` (`tests.api.draft_support`). Fictional text only."""

from __future__ import annotations

import hashlib
import time
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.kernel.json_forms import compact_json_text
from tests.api.draft_support import draft_text, draft_tool
from tests.api.routes.data.test_instance_data_routes import IRI_BASE, MODEL, PREFIX_LINES
from tests.api.routes.threads.test_threads_routes import _rpc, _started_turn, _tool
from tests.api.threads_setup import (
    SERVER_ORIGIN,
    ApiWorld,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.support import at, each
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

INLINE_BYTES: Final = 2048
"""A connector frame's inline budget far below the draft's output."""
CHECK_SECONDS: Final = 60


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        # Its first line lands in the base configuration's [threads.tools] table.
        extra_configuration=(
            f"maximum_inline_input_bytes = {INLINE_BYTES}\n"
            f'[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f'[data.identifiers]\niri_base = "{IRI_BASE}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client, model=MODEL, checked=True)
    finally:
        release_test_database(settings)


def _statement(local: str) -> dict[str, JsonValue]:
    return {
        "turtle": f'entity:{local} a ex:Person ; ex:name "Ortwin Fabelmann" .',
        "evidence": [{"segment_path": "head", "quote": "Ortwin Fabelmann"}],
    }


def _entries(world: ApiWorld) -> list[dict[str, JsonValue]]:
    listed = world.client.get(f"/api/threads/{world.thread_id}/entries", headers=world.headers)
    assert listed.status_code == 200, listed.text
    return [entry for entry in each(listed.json(), "entries") if isinstance(entry, dict)]


def _payloads(world: ApiWorld, kind: str) -> list[dict[str, JsonValue]]:
    return [
        payload
        for payload in (entry["payload"] for entry in _entries(world))
        if isinstance(payload, dict) and payload.get("kind") == kind
    ]


def written_entry(world: ApiWorld, kind: str, *, after: int = 0) -> dict[str, JsonValue]:
    """The newest entry of `kind` after entry `after`, once the server's background runner has
    written one."""
    deadline = time.monotonic() + CHECK_SECONDS
    while time.monotonic() < deadline:
        written = [
            entry
            for entry in _entries(world)
            if at(entry, "payload", "kind") == kind and int(str(entry["number"])) > after
        ]
        if written:
            return written[-1]
        time.sleep(0.2)
    problems = _payloads(world, "problem")
    detail = f"no {kind} entry was written; problems: {problems}"
    raise AssertionError(detail)


def _check_step_finished(world: ApiWorld) -> dict[str, JsonValue]:
    payload = written_entry(world, "tool_turn_finished")["payload"]
    assert isinstance(payload, dict)
    return payload


def test_the_agent_checks_its_draft_by_line_submits_it_and_the_next_step_reads_it_whole(
    api_world: ApiWorld,
) -> None:
    world = api_world
    many = [_statement(f"ortwin{number}") for number in range(30)]
    whole = draft_text(many, PREFIX_LINES)
    broken = "".join(
        f"{line}\n"
        for line in (
            compact_json_text({"prefixes": PREFIX_LINES}),
            compact_json_text(_statement("ortwin")),
            "{not one JSON object",
            compact_json_text(
                {
                    "turtle": 'entity:imma a ex:Person ; ex:name "Imma" .',
                    "evidence": [{"segment_path": "head", "quote": "Imma Erfunden"}],
                }
            ),
        )
    )
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        draft = at(start, "draft")
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        listed = _rpc(world, token, "tools/list")
        tools = {str(at(tool, "name")) for tool in each(listed, "result", "tools")}
        # As the rehearsal's agent did (1 Dec): it reads its Thread before it writes.
        read = _tool(world, token, "read_thread_entries", {"entry": "#1", "after": 2})
        checked = draft_tool(world, connector, token, "check_instance_data", broken)
        outputs_after_check = _payloads(world, "step_output")
        submitted = draft_tool(world, connector, token, "submit_instance_data", whole)
        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")
        check_step = _check_step_finished(world)

    assert draft == {"output": "instance_data", "continues": False}
    assert "check_instance_data" in tools, "the check comes with the submission"
    assert checked["isError"] is False, checked
    problems = at(checked, "structuredContent", "problems")
    assert isinstance(problems, list)
    assert sorted(int(str(at(problem, "line"))) for problem in problems) == [3, 4], problems
    assert "quote occurs nowhere" in str(problems)
    assert at(checked, "structuredContent", "coverage", "statements") == 2
    assert outputs_after_check == [], "a check records nothing"

    assert submitted["isError"] is False, submitted
    assert at(submitted, "structuredContent", "accepted") == len(many)
    (call,) = (
        payload
        for payload in _payloads(world, "tool_call")
        if payload.get("tool") == "submit_instance_data"
    )
    data = whole.encode()
    assert at(call, "arguments", "draft_sha256") == f"sha256:{hashlib.sha256(data).hexdigest()}"
    assert "Ortwin Fabelmann" not in compact_json_text(call), "the call keeps no draft text"

    assert len(compact_json_text(at(_payloads(world, "step_output")[0], "output"))) > INLINE_BYTES
    assert at(check_step, "outcome") == "completed", check_step

    # The submission is the step's extraction result, recorded with its statements, which
    # the accept step reads (K-3); reading the Thread recorded entries, not versions, as read.
    assert read["isError"] is False, read
    assert _payloads(world, "problem") == []
    output_entry = at(submitted, "structuredContent", "output_entry")
    extraction = world.client.get(
        f"/api/knowledge-data/extractions/{world.thread_id}/{output_entry}", headers=world.headers
    )
    assert extraction.status_code == 200, extraction.text
    assert len(each(extraction.json(), "instance_statements")) == len(many)
