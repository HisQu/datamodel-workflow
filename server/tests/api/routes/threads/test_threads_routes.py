"""Threads over HTTP and their two sockets, with module A's real tokens (threads.md,
mcp-endpoint.md, connector-protocol.md): the MCP endpoint's protocol rules and permission
denials, recorded tool calls, the browser socket's reconnect, and revocation. Fictional
people, devices and texts only."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from dmw.accounts import SystemGroup
from dmw.api.application import create_app
from dmw.threads.preparation.step_catalogue.catalogue import READ_REACH
from tests.api.account_signup import signed_in_invitee
from tests.api.project_groups import project_group_id
from tests.api.threads_setup import (
    ENTRY,
    SERVER_ORIGIN,
    ApiWorld,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    publish_workflow,
    receive_until,
)
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.support import at, each, facts_of, step_progress, workflow_of
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

pytestmark = pytest.mark.mongo_integration

MCP_HEADERS: Final = {"Accept": "application/json, text/event-stream"}
COMPLETION_WAIT_SECONDS: Final = 30


@pytest.fixture
def api_world(tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    if limit := getattr(request, "param", None):
        settings = settings.model_copy(
            update={"content": settings.content.model_copy(update={"maximum_listed_items": limit})}
        )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _rpc(
    world: ApiWorld, token: str, method: str, params: dict[str, JsonValue] | None = None
) -> dict[str, JsonValue]:
    response = world.client.post(
        "/api/mcp",
        headers={**MCP_HEADERS, "Authorization": f"Bearer {token}"},
        json={"jsonrpc": "2.0", "id": 7, "method": method, "params": params or {}},
    )
    assert response.status_code == 200, response.text
    body: dict[str, JsonValue] = response.json()
    return body


def _tool(
    world: ApiWorld, token: str, name: str, arguments: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    body = _rpc(world, token, "tools/call", {"name": name, "arguments": arguments})
    result = body["result"]
    assert isinstance(result, dict)
    return result


def _problem_code(result: dict[str, JsonValue]) -> object:
    assert result["isError"] is True
    return at(result, "structuredContent", "problem", "code")


def _assert_wrong_arguments_are_a_tool_error(world: ApiWorld, token: str) -> None:
    """Wrong arguments are a result the agent can read and correct, not a protocol error."""
    malformed = _tool(world, token, "read_source_text", {"include_segments": "yes"})
    assert _problem_code(malformed) == "request_validation_failed"
    detail = str(at(malformed, "structuredContent", "problem", "detail"))
    assert "read_source_text" in detail
    assert "reference" in detail
    assert "Correct them" in detail


def _started_turn(world: ApiWorld, connector: WebSocketTestSession) -> dict[str, JsonValue]:
    attached = world.client.post(
        f"/api/threads/{world.thread_id}/attach",
        json={"connector_id": world.connector_id},
        headers=world.headers,
    )
    assert attached.status_code == 200, attached.text
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    return start


@pytest.mark.parametrize("api_world", [100], indirect=True)
def test_mcp_key_lookup_below_the_old_page_size(api_world: ApiWorld) -> None:
    """Spec: SOT-10a: a bound key resolves when maximum_listed_items is below 200."""
    with connected_connector(api_world) as connector:
        start = _started_turn(api_world, connector)
        token = str(at(start, "mcp", "token"))
        read = _tool(api_world, token, "read_source_text", {"reference": "1/1"})
        assert read["isError"] is False, read
        assert at(read, "structuredContent", "text") == ENTRY


def test_start_thread_on_segment_and_reject_missing_path(api_world: ApiWorld) -> None:
    world = api_world
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    document = str(bindings["subject"])
    for path, status in (("subentry.1", 201), ("subentry.999", 404)):
        response = world.client.post(
            f"/api/projects/{world.project_id}/threads",
            headers=world.headers,
            json={
                "title": "One segment",
                "workflow": workflow_of(world.thread_body),
                "bindings": {**bindings, "subject": f"{document}#{path}"},
                "settings": facts_of(world.thread_body)["settings"],
                "client_request_id": f"start-{path}",
            },
        )
        assert response.status_code == status, response.text
        if status == 201:
            assert at(response.json(), "facts", "bindings", "subject") == f"{document}#{path}"
            world.thread_body = response.json()

    listed = world.client.get(
        f"/api/projects/{world.project_id}/threads", headers=world.headers
    ).json()
    assert any(t["subject"] == f"{document}#subentry.1" for t in listed)
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        # A subentry's sibling stays outside; its head is its context (#104), cited below.
        sibling = _tool(
            world,
            token,
            "submit_annotations",
            {"annotations": [{"segment_path": "subentry.2", "quote": "Ortwin", "label": "person"}]},
        )
        assert _problem_code(sibling) == "output_invalid"
        wrong_version = _tool(
            world,
            token,
            "submit_annotations",
            {
                "document": f"{document.partition('@')[0]}@{'a' * 40}",
                "annotations": [],
            },
        )
        assert _problem_code(wrong_version) == "output_invalid"
        accepted = _tool(
            world,
            token,
            "submit_annotations",
            {
                "annotations": [
                    {"segment_path": "subentry.1", "quote": "Sonstwo", "label": "place"},
                    {"segment_path": "head", "quote": "Ortwin", "label": "person"},
                ]
            },
        )
        assert accepted["isError"] is False, accepted
        starts = [
            at(accepted, "structuredContent", "annotations", "annotations", index, "start")
            for index in (0, 1)
        ]
        assert ENTRY.index("Ortwin") in starts
        assert ENTRY.index("Sonstwo") in starts


def test_a_starts_route_options_read_only_this_projects_workflow_and_content(
    api_world: ApiWorld,
) -> None:
    """Spec: F106, TR-A2-04 with security review M-3 (Sol S2): a start's route options and
    automatic host read what the start names only when it is the project's own, as a start
    checks it. The second project's Workflow and content version are real and readable to the
    same person, so only that check refuses them."""
    world = api_world
    bindings = facts_of(world.thread_body)["bindings"]
    assert isinstance(bindings, dict)
    own = {
        "workflow": workflow_of(world.thread_body),
        "content_version": bindings["content_version"],
        "connector_id": world.connector_id,
    }
    other_project = world.client.post(
        "/api/projects", json={"name": "Another fictional project"}, headers=world.headers
    )
    assert other_project.status_code == 201, other_project.text
    other_workflow, other_content = publish_workflow(
        world.client, world.headers, str(other_project.json()["id"])
    )
    other = {**own, "workflow": other_workflow, "content_version": other_content}
    path = f"/api/projects/{world.project_id}/route-options"

    allowed = world.client.post(path, headers=world.headers, json=own)
    foreign_pair = world.client.post(path, headers=world.headers, json=other)
    foreign_content = world.client.post(
        path, headers=world.headers, json={**own, "content_version": other_content}
    )

    assert allowed.status_code == 200, allowed.text
    assert foreign_pair.status_code >= 400, foreign_pair.text
    # Asked with no PC, it answers only whether the start needs an LLM (Sol R3 S9).
    no_pc = world.client.post(
        path,
        headers=world.headers,
        json={"workflow": own["workflow"], "content_version": own["content_version"]},
    )
    assert no_pc.status_code == 200, no_pc.text
    assert (no_pc.json()["options"], no_pc.json()["needs_route"]) == ([], True)
    assert foreign_content.status_code >= 400, foreign_content.text
    # The start's first LLM, automatic hosting's choice, reads under the same checks (Sol R1).
    host_path = f"/api/projects/{world.project_id}/automatic-host"
    question = {"workflow": own["workflow"], "content_version": own["content_version"]}
    own_host = world.client.post(host_path, headers=world.headers, json=question)
    foreign_host = world.client.post(
        host_path,
        headers=world.headers,
        json={"workflow": other_workflow, "content_version": other_content},
    )
    assert own_host.status_code == 200, own_host.text
    assert foreign_host.status_code >= 400, foreign_host.text


def test_mcp_tools_check_turn_tool_and_token_and_are_recorded(api_world: ApiWorld) -> None:
    world = api_world
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        mcp = start["mcp"]
        assert isinstance(mcp, dict)
        token = str(mcp["token"])
        assert mcp["url"] == f"{SERVER_ORIGIN}/api/mcp"

        assert world.client.get("/api/mcp").status_code == 405
        assert (
            world.client.post(
                "/api/mcp", headers={**MCP_HEADERS, "Authorization": "Bearer dmwm_made-up"}, json={}
            ).status_code
            == 401
        )
        batch = world.client.post(
            "/api/mcp", headers={**MCP_HEADERS, "Authorization": f"Bearer {token}"}, json=[{}]
        )
        assert batch.status_code == 400
        foreign = world.client.post(
            "/api/mcp",
            headers={
                **MCP_HEADERS,
                "Authorization": f"Bearer {token}",
                "Origin": "https://x.invalid",
            },
            json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        )
        assert foreign.status_code == 403

        initialized = _rpc(world, token, "initialize", {"protocolVersion": "2025-11-25"})
        assert at(initialized, "result", "serverInfo", "name") == "dmw"
        listed = _rpc(world, token, "tools/list")
        names = {at(tool, "name") for tool in each(listed, "result", "tools")}
        assert names == {"submit_annotations", *READ_REACH}, "its step's tools and every read"

        # The agent may call before the hub has stored the connector's `turn.accepted`: a
        # call from the turn's own session is its acceptance (mcp-endpoint.md, step 2).
        early = _tool(world, token, "read_source_text", {"reference": "1/1"})
        assert early["isError"] is False, early

        accept_turn(connector, start)
        not_allowed = _tool(world, token, "propose_term_candidates", {"terms": []})
        assert _problem_code(not_allowed) == "tool_not_allowed"
        unknown = _rpc(world, token, "tools/call", {"name": "delete_everything", "arguments": {}})
        assert at(unknown, "error", "code") == -32602
        _assert_wrong_arguments_are_a_tool_error(world, token)

        read = _tool(
            world, token, "read_source_text", {"reference": "1/1", "include_segments": True}
        )
        assert read["isError"] is False
        assert "Ortwin Fabelmann" in str(at(read, "structuredContent", "text"))
        exact_document = _read_exact_source(world, token, read)

        # A submission is refused only when nothing in it can be recorded (TB3-03); a partial
        # one records what anchors (test_selected_entries).
        wrong = _tool(
            world,
            token,
            "submit_annotations",
            {"annotations": [{"segment_path": "head", "quote": "Ortwin", "label": "dragon"}]},
        )
        assert _problem_code(wrong) == "output_invalid"
        accepted = _tool(
            world,
            token,
            "submit_annotations",
            {
                "annotations": [
                    {"segment_path": "head", "quote": "Ortwin Fabelmann", "label": "person"},
                    {"segment_path": "subentry.1", "quote": "Sonstwo", "label": "place"},
                ]
            },
        )
        assert accepted["isError"] is False, accepted
        anchored = at(accepted, "structuredContent", "annotations", "annotations", 0)
        assert at(anchored, "start") == 0
        assert at(anchored, "end") == len("Ortwin Fabelmann")

        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        assert receive_until(connector, "turn.finished.ack")["type"] == "turn.finished.ack"
        # Still connected: leaving the test socket would cancel the runner's advance.
        entries = _entries_once_the_workflow_completed(world)

    kinds = [at(entry, "payload", "kind") for entry in entries]
    assert kinds.count("tool_call") >= 4, "allowed and refused calls of the running turn"
    assert kinds.count("step_output") == 1, "the invalid submission recorded nothing"
    assert kinds[-2:] == ["turn_finished", "workflow_event"]
    outcomes = [
        at(entry, "payload", "outcome")
        for entry in entries
        if at(entry, "payload", "kind") == "tool_call"
    ]
    # Refused calls are recorded too: by the turn's tools, the output check and the arguments.
    assert {"tool_not_allowed", "output_invalid", "request_validation_failed"} <= set(outcomes)
    _assert_named_source_read(entries, exact_document)
    thread = world.client.get(f"/api/threads/{world.thread_id}", headers=world.headers).json()
    assert step_progress(thread) == {"annotate": "done"}


def _entries_once_the_workflow_completed(world: ApiWorld) -> list[dict[str, JsonValue]]:
    """The Thread's entries once the runner recorded the completed workflow. It advances
    after acknowledging the finished turn, so the event may land after the ack."""
    deadline = time.monotonic() + COMPLETION_WAIT_SECONDS
    while True:
        entries: list[dict[str, JsonValue]] = world.client.get(
            f"/api/threads/{world.thread_id}/entries", params={"after": 0}, headers=world.headers
        ).json()["entries"]
        last = at(entries[-1], "payload")
        completed = isinstance(last, dict) and last.get("event") == "completed"
        if completed or time.monotonic() > deadline:
            return entries
        time.sleep(0.05)


def _read_exact_source(world: ApiWorld, token: str, read: dict[str, JsonValue]) -> str:
    exact_document = str(at(read, "structuredContent", "document"))
    pinned_read = _tool(world, token, "read_source_text", {"reference": exact_document})
    assert pinned_read["isError"] is False
    return exact_document


def _assert_named_source_read(entries: list[dict[str, JsonValue]], exact_document: str) -> None:
    calls = [
        at(entry, "payload") for entry in entries if at(entry, "payload", "kind") == "tool_call"
    ]
    pinned = next(
        call
        for call in calls
        if at(call, "arguments")
        == {"reference": exact_document, "offset": 0, "max_characters": None}
    )
    assert at(pinned, "references_read") == [exact_document]
    assert at(pinned, "result_summary", "reference") == exact_document
    en, de = str(at(pinned, "summary", "en")), str(at(pinned, "summary", "de"))
    assert str(at(pinned, "result_summary", "name")) in en
    assert exact_document not in en + de


def test_browser_socket_delivers_exactly_the_missed_entries(api_world: ApiWorld) -> None:
    world = api_world
    for index in range(3):
        posted = world.client.post(
            f"/api/threads/{world.thread_id}/messages",
            json={"text": f"Fictional note {index}", "client_message_id": f"note-{index}"},
            headers=world.headers,
        )
        assert posted.status_code == 201, posted.text
    headers = {"origin": "http://testserver", "cookie": world.cookie}
    live_path = f"/api/threads/live?dmw_session={world.session_tag}"
    with world.client.websocket_connect(live_path, headers=headers) as live:
        live.send_json({"type": "subscribe", "thread_id": world.thread_id, "after_entry": 2})
        backfill = each(receive_until(live, "entries"), "entries")
        assert [at(entry, "number") for entry in backfill] == [3, 4]
        world.client.post(
            f"/api/threads/{world.thread_id}/messages",
            json={"text": "A new fictional note", "client_message_id": "note-new"},
            headers=world.headers,
        )
        pushed = each(receive_until(live, "entries"), "entries")
        assert [at(entry, "number") for entry in pushed] == [5]

    with (
        pytest.raises(WebSocketDisconnect),
        world.client.websocket_connect(
            live_path,
            headers={"origin": "https://elsewhere.invalid", "cookie": world.cookie},
        ) as refused,
    ):
        refused.receive_json()


def test_revoking_the_connector_closes_its_socket_and_ends_its_tokens(api_world: ApiWorld) -> None:
    world = api_world
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        assert _rpc(world, token, "ping")["result"] == {}

        revoked = world.client.delete(
            f"/api/connectors/{world.connector_id}", headers=world.headers
        )
        assert revoked.status_code == 200, revoked.text
        assert receive_until(connector, "connector.revoked")["type"] == "connector.revoked"
        with pytest.raises(WebSocketDisconnect) as closed:
            connector.receive_json()
        assert closed.value.code == 4403

    after = world.client.post(
        "/api/mcp",
        headers={**MCP_HEADERS, "Authorization": f"Bearer {token}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
    )
    assert after.status_code == 401
    assert after.headers["www-authenticate"] == 'Bearer error="invalid_token"'
    thread = world.client.get(f"/api/threads/{world.thread_id}", headers=world.headers).json()
    assert at(thread, "facts", "state") == "saved"
    listed = world.client.get("/api/connectors", headers=world.headers).json()
    assert listed[0]["status"]["online"] is False


def test_a_reader_is_told_what_opens_the_runs_actions_that_need_proposing(
    api_world: ApiWorld,
) -> None:
    """GS-8: module C serves A's refusal, `missing_permission`, with A's remedy: a reader may
    not fork the Run or save it as a Workflow, which need Propose, and is told who could give
    it. The world's project has no administrator of its own, so the installation's is named."""
    world = api_world
    readers = project_group_id(world.client, world.headers, world.project_id, SystemGroup.READERS)
    reader, _ = signed_in_invitee(
        world.client, world.headers, "bo.reader@example.invalid", "Bo Reader", [readers]
    )

    overview = world.client.get(f"/api/threads/{world.thread_id}", headers=reader)

    assert overview.status_code == 200, overview.text
    actions = {
        at(action, "action"): action for action in each(overview.json(), "viewer", "actions")
    }
    for name in ("fork", "save_as_workflow"):
        assert at(actions[name], "refusal") == "missing_permission", name
        assert at(actions[name], "remedy") == {
            "needs": "propose",
            "holders": ["Administrators", "Contributors"],
            "holder_groups": [
                {"name": "Administrators", "system": "project_administrators"},
                {"name": "Contributors", "system": "contributors"},
            ],
            "deciders": ["Ada Fictional"],
            "can_request": True,
        }, name
