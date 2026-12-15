"""Spec (the owner, 15 Dec: "the admins will rerun the one that the reader sends"; F105, T-10):
a reading round's lead, who may propose, forks the Run that made a result at its waiting review,
hosts the fork on their own connector, and talks with the agent there with what a reader found
missing; the agent's corrected result is recorded as the fork's own result, and the original
Run's result stays as it was. MongoDB; the fake connector answers `draft.read`
(`tests.api.draft_support`). Fictional people and text only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from tests.api.draft_support import draft_text, draft_tool
from tests.api.routes.data.knowledge_world import member, ok
from tests.api.routes.data.test_instance_data_drafts import _payloads, _statement, written_entry
from tests.api.routes.data.test_instance_data_routes import PREFIX_LINES
from tests.api.routes.data.test_instance_data_talks import _finish
from tests.api.routes.threads.test_threads_routes import _started_turn
from tests.api.threads_setup import (
    accept_turn,
    connected_connector,
    pair_connector,
    receive_until,
)
from tests.support import at, each

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration
pytest_plugins = ("tests.api.routes.data.test_instance_data_talks",)  # its `talk_world`

REQUEST = "Missing: 'cleric of the diocese of Nirgendwo' (O2, an office). Please add it."


def _results_of(world: ApiWorld, thread_id: str) -> list[str]:
    listing = ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    return [
        str(at(item, "source"))
        for item in each(listing, "items")
        if str(at(item, "source")).startswith(f"{thread_id}#")
    ]


def test_a_fork_at_the_waiting_review_talks_with_the_agent_and_records_its_own_result(
    talk_world: ApiWorld,
) -> None:
    world = talk_world
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        accept_turn(connector, start)
        token = str(at(start, "mcp", "token"))
        first = draft_tool(
            world,
            connector,
            token,
            "submit_instance_data",
            draft_text([_statement("ortwin")], PREFIX_LINES),
        )
        assert first["isError"] is False, first
        _finish(connector, start)
        review = int(str(written_entry(world, "human_step_requested")["number"]))
    original = _results_of(world, world.thread_id)
    assert len(original) == 1, original

    # The round's lead may propose and reads the Run; someone else ran it.
    lead, _ = member(world, "lea.leitung@example.invalid", SystemGroup.CONTRIBUTORS)
    forked = ok(
        world.client.post(
            f"/api/threads/{world.thread_id}/fork",
            json={
                "at_entry": review,
                "title": "Fill what is missing",
                "client_request_id": "fork-1",
            },
            headers=lead,
        ),
        201,
    )
    connector_id, private_key = pair_connector(world.client, lead)
    fork = replace(
        world, headers=lead, connector_id=connector_id, private_key=private_key, thread_body=forked
    )
    with connected_connector(fork) as leads:
        attached = world.client.post(
            f"/api/threads/{fork.thread_id}/attach",
            json={"connector_id": connector_id},
            headers=lead,
        )
        assert attached.status_code == 200, attached.text
        talked = world.client.post(
            f"/api/threads/{fork.thread_id}/talks",
            json={"review_entry": review, "request": REQUEST, "client_request_id": "talk-1"},
            headers=lead,
        )
        assert talked.status_code == 201, talked.text
        talk = receive_until(leads, "turn.start")["payload"]
        assert isinstance(talk, dict)
        accept_turn(leads, talk)
        talk_token = str(at(talk, "mcp", "token"))
        corrected = draft_text(
            [
                _statement("ortwin"),
                {
                    "turtle": 'entity:fabelmann a ex:Person ; ex:name "Ortwin Fabelmann" .',
                    "evidence": [{"segment_path": "head", "quote": "cleric"}],
                },
            ],
            PREFIX_LINES,
        )
        submitted = draft_tool(fork, leads, talk_token, "submit_instance_data", corrected)
        assert submitted["isError"] is False, submitted
        _finish(leads, talk)
        written_entry(fork, "step_output")

    assert REQUEST in str(at(talk, "input")), "the agent reads the request the person wrote"
    assert at(talk, "step_key") == "annotate", "a talk is a run of the reviewed step"
    assert len(_payloads(fork, "step_output")) == 2, "the fork keeps the first output and adds one"
    assert len(_results_of(world, fork.thread_id)) == 1, "the fork records its own result"
    assert _results_of(world, world.thread_id) == original, "the original Run's result stays"
