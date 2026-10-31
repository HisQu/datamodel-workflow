"""The pinned library extraction and its human revision, with fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.library_extraction import connected_connector, extractions, library_thread, prepare
from tests.api.routes.data.knowledge_world import member as _member
from tests.api.routes.data.test_instance_data_routes import (
    PREFIX_LINES,
    _ok,
    _ok_list,
    _problems,
    _statement,
)
from tests.api.routes.threads.test_threads_routes import _rpc, _started_turn, _tool
from tests.api.threads_setup import accept_turn, message, receive_until
from tests.support import at, each, step_progress, waiting_request
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_library_extraction_records_a_review_with_stable_individuals(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    world = library_world
    library_thread(world, seeded_library.library_project_id)

    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        prepare(connector, start)
        next_start = receive_until(connector, "turn.start")["payload"]
        assert isinstance(next_start, dict)
        start = next_start
        assert at(start, "step_key") == "extract"
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        tools = _rpc(world, token, "tools/list")
        names = {str(at(tool, "name")) for tool in each(tools, "result", "tools")}
        assert "submit_instance_data" in names
        assert "propose_change_set" not in names
        assert _tool(world, token, "propose_change_set", {})["isError"] is True
        refused = _tool(
            world,
            token,
            "submit_instance_data",
            {
                "prefixes": PREFIX_LINES,
                "statements": [_statement("ex:Person a owl:Class .", "head", "cleric")],
            },
        )
        assert "never data model terms" in _problems(refused)
        submitted = _tool(
            world,
            token,
            "submit_instance_data",
            {
                "prefixes": PREFIX_LINES,
                "statements": [
                    _statement(
                        'entity:ortwin a ex:Person ; ex:name "Ortwin Fabelmann" .',
                        "head",
                        "Ortwin Fabelmann",
                    ),
                    _statement(
                        "entity:ortwin ex:livesIn entity:sonstwo . entity:sonstwo a ex:Monastery .",
                        "subentry.1",
                        "Sonstwo",
                    ),
                ],
            },
        )
        assert submitted["isError"] is False, submitted
        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")
        (first,) = extractions(world)
        assert at(first, "state") == "proposed"
        assert len(each(first, "instance_statements")) == 2
        assert at(first, "facts", "instance_data") is not None
        assert str(at(first, "instance_statements", 1, "evidence", 0, "segment")).endswith(
            "#subentry.1"
        )
        assert at(first, "instance_statements", 0, "evidence", 0, "quote") == "Ortwin Fabelmann"
        thread = _ok(world.client.get(f"/api/threads/{world.thread_id}", headers=world.headers))
        entries = _ok(
            world.client.get(f"/api/threads/{world.thread_id}/entries", headers=world.headers)
        )
        outputs = [
            at(entry, "payload", "output")
            for entry in each(entries, "entries")
            if at(entry, "payload", "kind") == "step_output"
            and at(entry, "payload", "part") == "result"
        ]
        assert outputs
        _ok(
            world.client.post(
                f"/api/threads/{world.thread_id}/human-inputs",
                headers=world.headers,
                json={
                    "answers_entry": waiting_request(thread),
                    "result": outputs[-1],
                    "comment": "Confirmed against the fictional source.",
                    "client_request_id": "confirm",
                },
            ),
            201,
        )
        results = extractions(world)
        assert len(results) == 2
        assert all(at(result, "state") == "proposed" for result in results)
        (revision,) = [
            result
            for result in results
            if at(result, "facts", "generation", "kind") == "human_review"
        ]
        curator_headers = _assert_knowledge_inbox(world, revision)
        assert at(revision, "facts", "instance_data", "entity_root") == first["source"]
        assert at(revision, "facts", "generation", "reviewed_output") == first["source"]
        for original, reviewed in zip(
            each(first, "instance_statements"), each(revision, "instance_statements"), strict=True
        ):
            assert at(original, "triples") == at(reviewed, "triples")
            assert at(original, "evidence") == at(reviewed, "evidence")
        assert at(first, "facts", "instance_data", "entity_root") is None
        assert any(
            "/entities/ortwin>" in str(triple)
            for statement in each(first, "instance_statements")
            for triple in each(statement, "triples")
        )
        finished = _ok(world.client.get(f"/api/threads/{world.thread_id}", headers=world.headers))
        assert step_progress(finished)["review_extraction"] == "done"
        # The reviewed result waits in its acceptance step for a curator (ADR-0026 slice 3a).
        assert step_progress(finished)["accept"] == "in_progress"
        assert at(finished, "facts", "detail", "open_turn") is None
        _accept_in_its_step(world, finished, revision, curator_headers)


def _accept_in_its_step(
    world: ApiWorld,
    finished: dict[str, JsonValue],
    revision: dict[str, JsonValue],
    curator_headers: dict[str, str],
) -> None:
    """Only the result's curator answers its acceptance step, in this Thread (slice 3a)."""
    accept = {
        "answers_entry": waiting_request(finished),
        "choice": "accept",
        "comment": None,
        "client_request_id": "accept",
    }
    refused = world.client.post(
        f"/api/threads/{world.thread_id}/human-inputs", headers=world.headers, json=accept
    )
    assert refused.status_code == 403, "the author no longer curates knowledge data"
    _ok(
        world.client.post(
            f"/api/threads/{world.thread_id}/human-inputs", headers=curator_headers, json=accept
        ),
        201,
    )
    thread_id, entry = str(revision["source"]).split("#")
    decided = _ok(
        world.client.get(
            f"/api/knowledge-data/extractions/{thread_id}/{entry}", headers=world.headers
        )
    )
    assert at(decided, "state") == "accepted"
    assert at(decided, "review") == {"thread_id": world.thread_id, "step_key": "accept"}


def _assert_knowledge_inbox(world: ApiWorld, revision: dict[str, JsonValue]) -> dict[str, str]:
    """The inbox lists the revision for its curator; their headers."""
    reviewer = str(at(revision, "facts", "generation", "reviewer"))
    assert revision["working_state_of"] == reviewer
    inbox = _ok(
        world.client.get(f"/api/projects/{world.project_id}/reviews/inbox", headers=world.headers)
    )
    assert at(inbox, "knowledge_data", "my_proposals", 0, "source") == revision["source"]
    inbox = _ok(
        world.client.get(f"/api/projects/{world.project_id}/reviews/inbox", headers=world.headers)
    )
    assert len(each(inbox, "knowledge_data", "waiting_for_me")) == 2
    for assignment in _ok_list(
        world.client.get(f"/api/projects/{world.project_id}/curators", headers=world.headers)
    ):
        if at(assignment, "item_kind") == "knowledge_data":
            removed = world.client.delete(
                f"/api/projects/{world.project_id}/curators/{at(assignment, 'id')}",
                headers=world.headers,
            )
            assert removed.status_code == 204
    own = _ok(
        world.client.get(f"/api/projects/{world.project_id}/reviews/inbox", headers=world.headers)
    )
    assert at(own, "knowledge_data", "waiting_for_me") == []
    assert at(own, "knowledge_data", "my_proposals", 0, "source") == revision["source"]
    curator_headers, curator = _member(
        world,
        "bo.knowledge-curator@example.invalid",
        {"project_id": world.project_id, "role": "contributor"},
    )
    _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/curators",
            headers=world.headers,
            json={"user_id": curator, "item_kind": "knowledge_data", "item_id": None},
        ),
        201,
    )
    waiting = _ok(
        world.client.get(f"/api/projects/{world.project_id}/reviews/inbox", headers=curator_headers)
    )
    assert at(waiting, "knowledge_data", "my_proposals") == []
    assert revision["source"] in [
        at(item, "source") for item in each(waiting, "knowledge_data", "waiting_for_me")
    ]
    return curator_headers
