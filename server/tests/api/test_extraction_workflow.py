"""The pinned library extraction and its human revision, with fictional data only."""

from __future__ import annotations

import base64
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.routes.data.knowledge_world import member as _member
from tests.api.routes.data.test_instance_data_routes import (
    MODEL,
    PREFIX_LINES,
    _ok,
    _ok_list,
    _problems,
    _statement,
    api_world,
)
from tests.api.routes.threads.test_threads_routes import _rpc, _started_turn, _tool
from tests.api.threads_setup import SERVER_ORIGIN, SUBPROTOCOL, message, receive_until
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each
from tests.threads.fictional_threads import capability_report, finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration
__all__ = ["api_world"]
LIBRARY = Path(__file__).resolve().parents[2] / "seed" / "library"
WORKFLOW = "01a15e6f-3a8e-702a-97f7-3ac811a95a50"


@contextmanager
def _connector(world: ApiWorld) -> Iterator[WebSocketTestSession]:
    """The fake connector supports both tool turns and agent turns."""
    with world.client.websocket_connect(
        "/api/connectors/live", subprotocols=[SUBPROTOCOL]
    ) as socket:
        challenge = socket.receive_json()
        nonce = challenge["payload"]["nonce"]
        signature = world.private_key.sign(
            f"dmw-connector-auth/1\n{SERVER_ORIGIN}\n{world.connector_id}\n{nonce}".encode()
        )
        socket.send_text(
            message(
                "auth.response",
                {
                    "connector_id": world.connector_id,
                    "signature": base64.urlsafe_b64encode(signature).rstrip(b"=").decode(),
                    "connector_version": "0.0.1-fictional",
                    "protocol_versions": [1],
                    "features": ["tool_runs/1"],
                },
            )
        )
        assert socket.receive_json()["type"] == "connection.welcome"
        socket.send_text(
            message(
                "connector.hello",
                {
                    "report": capability_report(),
                    "running_turns": [],
                    "live_agent_sessions": [],
                    "pending_result_turn_ids": [],
                },
            )
        )
        assert socket.receive_json()["type"] == "connector.hello.ack"
        yield socket


def _prepare(socket: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    assert at(start, "route", "kind") == "tool_runtime"
    # Empty abbreviation table: identity expansion is the fictional tool's answer.
    units = at(start, "tool", "inputs", "units", "value")
    assert isinstance(units, list)
    socket.send_text(
        message(
            "turn.accepted",
            {
                "turn_id": start["turn_id"],
                "attempt": start["attempt"],
            },
        )
    )
    socket.send_text(
        message(
            "turn.finished",
            {
                "turn_id": start["turn_id"],
                "attempt": start["attempt"],
                "outcome": "completed",
                "tool_run": {
                    "runtime": {
                        "runtime": "node",
                        "runtime_version": "24.3.0",
                        "sdk_version": "1.0.0",
                    },
                    "run_digest": str(at(start, "tool", "run_digest")),
                    "memoized": False,
                    "outputs": {
                        "expanded": {
                            "kind": "text_units",
                            "value": units,
                            "digest": jcs_digest(units),
                        }
                    },
                    "usage": finished_payload(str(start["turn_id"]))["usage"],
                },
                "provider_contact": "none",
                "problem": None,
                "started_at": "2026-10-20T09:00:00.000Z",
                "finished_at": "2026-10-20T09:00:01.000Z",
            },
        )
    )
    receive_until(socket, "turn.finished.ack")


def _library_thread(world: ApiWorld) -> None:
    _bind_library(world, _seed_library(world))


def _seed_library(world: ApiWorld) -> str:
    """Seed the fictional library, the costly part of the world; the library's project ID."""
    api = DmwApiClient(TestClientTransport(world.client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    return seed_processes(
        api, read_process_seed(LIBRARY), project_name="Fictional library", user=user
    ).project_id


def _bind_library(world: ApiWorld, library_project_id: str) -> None:
    """Bind the project to the seeded library and start the library extraction thread."""
    client = world.client
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    library_version = api.project_content(library_project_id).latest_version
    roles: dict[str, JsonValue] = {}
    edits: list[JsonValue] = [
        {"operation": "create", "content": item.model_dump(mode="json")} for item in MODEL
    ]
    for number, (role, name, text) in enumerate(
        (
            ("corpus_description", "Fictional register", "An invented register of clerics."),
            (
                "annotation_guideline",
                "Fictional extraction guideline",
                "Extract only explicit facts.",
            ),
            (
                "ontology_conventions",
                "Fictional conventions",
                "Use only the pinned fictional model.",
            ),
        ),
        start=1,
    ):
        # Stable fictional IDs keep the bindings readable.
        item_id = f"019a0000-0000-7000-8000-{number:012d}"
        roles[role] = item_id
        edits.append(
            {
                "operation": "create",
                "item_id": item_id,
                "content": {"kind": "prompt", "name": name, "text": text, "description": text},
            }
        )
    table_id = "019a0000-0000-7000-8000-000000000004"
    roles["abbreviation_table"] = table_id
    edits.append(
        {
            "operation": "create",
            "item_id": table_id,
            "content": {
                "kind": "artifact",
                "name": "Fictional abbreviations",
                "description": "Empty fictional abbreviation table.",
                "derived_from": [],
                "media_type": "application/json",
                "schema": "dmw-abbreviation-table/1",
                "content": {"entries": [], "case_sensitive": True, "source": "Fictional test"},
            },
        }
    )
    edits.append(
        {
            "operation": "create",
            "content": {
                "kind": "artifact",
                "derived_from": [],
                "name": "Fictional bindings",
                "description": "Binds the extraction roles to fictional data.",
                "media_type": "application/json",
                "schema": "dmw-bindings/1",
                "content": {
                    "module": "project",
                    "libraries": {library_project_id: str(library_version)},
                    "roles": roles,
                    "workflows": [WORKFLOW],
                },
            },
        }
    )
    view = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            headers=world.headers,
            json={"title": "Bind the fictional extraction project", "edits": edits},
        ),
        201,
    )
    change_set_id = str(at(view, "change_set", "change_set_id"))
    review = api.review(change_set_id)
    # PCQ-5 checks only the project's own Workflows and those its bindings name.
    assert not review.open_findings.needs_acknowledgement, review.open_findings
    api.merge(change_set_id, review.review.head, "Reviewed fictional model and bindings.")
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    bindings = world.thread_body["bindings"]
    assert isinstance(bindings, dict)
    world.thread_body = _ok(
        client.post(
            f"/api/projects/{world.project_id}/threads",
            headers=world.headers,
            json={
                "title": "Extract the fictional entry",
                "workflow": api.item_reference(library_project_id, WORKFLOW),
                "bindings": {
                    **bindings,
                    "content_version": f"{content['collection_id']}@{view['head']}",
                },
                "settings": world.thread_body["settings"],
                "client_request_id": "library-extraction",
            },
        ),
        201,
    )


def _extractions(world: ApiWorld) -> list[dict[str, JsonValue]]:
    listing = _ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    results = []
    for summary in each(listing, "items"):
        thread, number = str(at(summary, "source")).split("#")
        results.append(
            _ok(
                world.client.get(
                    f"/api/knowledge-data/extractions/{thread}/{number}", headers=world.headers
                )
            )
        )
    return results


def test_library_extraction_records_a_review_with_stable_individuals(api_world: ApiWorld) -> None:
    world = api_world
    _library_thread(world)

    with _connector(world) as connector:
        start = _started_turn(world, connector)
        _prepare(connector, start)
        next_start = receive_until(connector, "turn.start")["payload"]
        assert isinstance(next_start, dict)
        start = next_start
        assert at(start, "step_key") == "extract"
        token = str(at(start, "mcp", "token"))
        connector.send_text(
            message("turn.accepted", {"turn_id": start["turn_id"], "attempt": start["attempt"]})
        )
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
        (first,) = _extractions(world)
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
                    "answers_entry": thread["open_human_step_entry"],
                    "result": outputs[-1],
                    "comment": "Confirmed against the fictional source.",
                    "client_request_id": "confirm",
                },
            ),
            201,
        )
        results = _extractions(world)
        assert len(results) == 2
        assert all(at(result, "state") == "proposed" for result in results)
        (revision,) = [
            result
            for result in results
            if at(result, "facts", "generation", "kind") == "human_review"
        ]
        _assert_knowledge_inbox(world, revision)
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
        assert at(finished, "workflow_progress", "review_extraction") == "done"
        assert at(finished, "workflow_progress", "assistant") == "due"
        assert finished["open_turn"] is None


def _assert_knowledge_inbox(world: ApiWorld, revision: dict[str, JsonValue]) -> None:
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
