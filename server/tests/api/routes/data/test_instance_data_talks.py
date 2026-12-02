"""Spec (F105 with threads.md T-3b; issue #272): a talk with the agent of an instance-data step
writes in that step's draft file. Its `turn.start` names the step's draft, continued, and
starts it with the result the talk is about, as draft lines; the agent checks and submits the
corrected result in the talk, and the review asks again. A turn without a draft, such as a
person's reply turn, is not offered the tools that read one, in its tools or its note, whatever
the Thread's reply tools name. MongoDB; the fake connector answers `draft.read`
(`tests.api.draft_support`). Fictional text only."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from tests.api.draft_support import draft_text, draft_tool
from tests.api.routes.data.test_instance_data_drafts import (
    CHECK_SECONDS,
    INLINE_BYTES,
    _payloads,
    _statement,
)
from tests.api.routes.data.test_instance_data_routes import IRI_BASE, MODEL, PREFIX_LINES
from tests.api.routes.threads.test_threads_routes import _started_turn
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
    from starlette.testclient import WebSocketTestSession

pytestmark = pytest.mark.mongo_integration

DRAFT_TOOLS: Final = ("check_instance_data", "submit_instance_data")
REQUEST: Final = "Ortwin is a cleric too: say so in a second statement."


@pytest.fixture
def talk_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f"maximum_inline_input_bytes = {INLINE_BYTES}\n"
            f'[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f'[data.identifiers]\niri_base = "{IRI_BASE}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(
                client, model=MODEL, talk=True, reply_dmw_tools=("read_source_text", *DRAFT_TOOLS)
            )
    finally:
        release_test_database(settings)


def _finish(connector: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
    receive_until(connector, "turn.finished.ack")


def _waiting_review(world: ApiWorld) -> int:
    """The review the runner asks once the step's turn finished: its request entry."""
    deadline = time.monotonic() + CHECK_SECONDS
    while time.monotonic() < deadline:
        listed = world.client.get(f"/api/threads/{world.thread_id}/entries", headers=world.headers)
        assert listed.status_code == 200, listed.text
        asked = [
            int(str(entry["number"]))
            for entry in each(listed.json(), "entries")
            if isinstance(entry, dict) and at(entry, "payload", "kind") == "human_step_requested"
        ]
        if asked:
            return asked[-1]
        time.sleep(0.2)
    never = "the review was never asked"
    raise AssertionError(never)


def test_a_talk_corrects_the_result_in_the_steps_draft_and_a_reply_gets_no_draft_tools(
    talk_world: ApiWorld,
) -> None:
    world = talk_world
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        first = draft_tool(
            world,
            connector,
            token,
            "submit_instance_data",
            draft_text([_statement("ortwin")], PREFIX_LINES),
        )
        assert first["isError"] is False, first
        _finish(connector, start)
        review = _waiting_review(world)

        talked = world.client.post(
            f"/api/threads/{world.thread_id}/talks",
            json={"review_entry": review, "request": REQUEST, "client_request_id": "talk-1"},
            headers=world.headers,
        )
        assert talked.status_code == 201, talked.text
        talk = receive_until(connector, "turn.start")["payload"]
        assert isinstance(talk, dict)
        accept_turn(connector, talk)
        talk_token = str(at(talk, "mcp", "token")) if talk.get("mcp") else token
        started = str(at(talk, "draft", "text"))
        corrected = (
            draft_text(
                [
                    {
                        "turtle": 'entity:fabelmann a ex:Person ; ex:name "Ortwin Fabelmann" .',
                        "evidence": [{"segment_path": "head", "quote": "cleric"}],
                    }
                ],
                PREFIX_LINES,
            )
            + started
        )
        checked = draft_tool(world, connector, talk_token, "check_instance_data", started)
        submitted = draft_tool(world, connector, talk_token, "submit_instance_data", corrected)
        _finish(connector, talk)

        posted = world.client.post(
            f"/api/threads/{world.thread_id}/messages",
            json={"text": "What did the agent change?", "client_message_id": "ask-1"},
            headers=world.headers,
        )
        assert posted.status_code == 201, posted.text
        reply = receive_until(connector, "turn.start")["payload"]
        assert isinstance(reply, dict)

    assert at(talk, "step_key") == "annotate", "a talk is a run of the reviewed step"
    assert at(talk, "draft", "output") == "instance_data"
    assert at(talk, "draft", "continues") is True, "an older connector keeps the step's draft"
    assert "Ortwin Fabelmann" in started, "the draft starts with the result the talk is about"
    talk_tools = at(talk, "tools", "dmw")
    assert isinstance(talk_tools, list)
    assert set(DRAFT_TOOLS) <= set(talk_tools)
    assert checked["isError"] is False, checked
    assert at(checked, "structuredContent", "problems") == [], "the started draft is clean"
    assert submitted["isError"] is False, submitted
    assert at(submitted, "structuredContent", "accepted") == 2
    outputs = _payloads(world, "step_output")
    assert [at(output, "turn_id") for output in outputs] == [start["turn_id"], talk["turn_id"]]

    assert at(reply, "kind") == "reply"
    assert reply.get("draft") is None
    reply_tools = at(reply, "tools", "dmw")
    assert isinstance(reply_tools, list)
    assert "read_source_text" in reply_tools
    assert not set(DRAFT_TOOLS) & set(reply_tools), "a turn without a draft is not offered them"
    note = "".join(
        str(at(block, "text"))
        for block in each(reply, "input")
        if isinstance(block, dict) and block.get("purpose") == "turn_note"
    )
    assert note, "the reply has its turn note"
    assert not any(tool in note for tool in DRAFT_TOOLS), note
