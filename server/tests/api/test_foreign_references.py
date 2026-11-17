"""References from another project are refused at every entry point (security review M-3):
Thread start and fork, attaching a Workflow, settings, an ad hoc step, and the MCP tools
that take a document. Project B is complete and usable on its own, so only the project
check refuses it. Fictional projects and texts only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.kernel.ids import CollectionId, ItemId
from tests.api.account_signup import signed_in_invitee
from tests.api.routes.threads.test_threads_routes import _problem_code, _started_turn, _tool
from tests.api.threads_setup import (
    ENTRY,
    SEGMENTATION,
    SERVER_ORIGIN,
    ApiWorld,
    _new,
    accept_turn,
    build_api_world,
    connected_connector,
)
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.support import at, facts_of, through_entry
from tests.threads.fictional_threads import (
    ANNOTATION_PROMPT,
    LABELS,
    annotation_step,
    one_step_workflow,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from httpx2 import Response
    from pydantic import JsonValue

pytestmark = pytest.mark.mongo_integration

FOREIGN: Final = "version_reference"
"""The guard's `resource_kind`: what tells it apart from any other not-found."""


@pytest.fixture
def api_world(tmp_path: Path) -> Iterator[ApiWorld]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        release_test_database(settings)


def _json(response: Response, status: int = 200) -> dict[str, JsonValue]:
    assert response.status_code == status, response.text
    body: dict[str, JsonValue] = response.json()
    return body


def _project_b(world: ApiWorld) -> dict[str, str]:
    """Another project of the same user, with its own document and annotation Workflow."""
    client, headers = world.client, world.headers
    project = _json(client.post("/api/projects", json={"name": "Project B"}, headers=headers), 201)
    project_id = str(project["id"])
    corpus = _json(
        client.post(
            f"/api/projects/{project_id}/corpora",
            json={"name": "B register", "segmentation": SEGMENTATION},
            headers=headers,
        ),
        201,
    )
    imported = _json(
        client.post(
            f"/api/corpora/{corpus['corpus_id']}/imports",
            json={
                "mode": "upsert",
                "expected_version": None,
                "segmentation": None,
                "documents": [{"key": "b/1", "text": ENTRY, "metadata": {}}],
            },
            headers=headers,
        )
    )
    version = str(imported["version"])
    listing = _json(
        client.get(
            f"/api/corpora/{corpus['corpus_id']}/versions/{version.split('@')[1]}/documents",
            headers=headers,
        )
    )
    documents = listing["documents"]
    assert isinstance(documents, list)
    assert isinstance(documents[0], dict)
    document = str(documents[0]["reference"])
    view = _json(
        client.post(
            f"/api/projects/{project_id}/content/change-sets",
            json={
                "title": "B's Workflow",
                "edits": [
                    {"operation": "create", "content": ANNOTATION_PROMPT.model_dump(mode="json")},
                    {"operation": "create", "content": LABELS.model_dump(mode="json")},
                ],
            },
            headers=headers,
        ),
        201,
    )
    change_set = view["change_set"]
    assert isinstance(change_set, dict)
    commits = f"/api/content/change-sets/{change_set['change_set_id']}/commits"
    prompt = _new(view, "prompt")
    step = annotation_step(prompt, _new(view, "label_list").split("@")[0], required=False)
    view = _json(
        client.post(
            commits,
            json={
                "expected_head": view["head"],
                "edits": [{"operation": "create", "content": step.model_dump(mode="json")}],
            },
            headers=headers,
        )
    )
    step_reference = _new(view, "step")
    workflow = one_step_workflow(step_reference, start="automatic")
    view = _json(
        client.post(
            commits,
            json={
                "expected_head": view["head"],
                "edits": [{"operation": "create", "content": workflow.model_dump(mode="json")}],
            },
            headers=headers,
        )
    )
    content = _json(client.get(f"/api/projects/{project_id}/content", headers=headers))
    return {
        "document": document,
        "segment": f"{document}#head",
        "prompt": prompt,
        "step": step_reference,
        "workflow": _new(view, "workflow"),
        "project_id": project_id,
        "corpus_version": version,
        "content_version": f"{content['collection_id']}@{view['head']}",
    }


def _assert_foreign(response: Response) -> None:
    assert response.status_code == 404, response.text
    assert at(response.json(), "details", "resource_kind") == FOREIGN


def _start_body(world: ApiWorld, **changes: JsonValue) -> dict[str, JsonValue]:
    started = world.thread_body
    body: dict[str, JsonValue] = {
        "title": "Another fictional Thread",
        "workflow": None,
        "bindings": facts_of(started)["bindings"],
        "settings": facts_of(started)["settings"],
        "client_request_id": "start-foreign",
    }
    return {**body, **changes}


def test_thread_start_refuses_another_projects_workflow_and_instructions(
    api_world: ApiWorld,
) -> None:
    world = api_world
    b = _project_b(world)
    url = f"/api/projects/{world.project_id}/threads"
    settings = facts_of(world.thread_body)["settings"]
    assert isinstance(settings, dict)

    _assert_foreign(
        world.client.post(
            url, json=_start_body(world, workflow=b["workflow"]), headers=world.headers
        )
    )
    _assert_foreign(
        world.client.post(
            url,
            json=_start_body(world, settings={**settings, "agent_instructions": b["prompt"]}),
            headers=world.headers,
        )
    )
    own = world.client.post(url, json=_start_body(world), headers=world.headers)
    assert own.status_code == 201, own.text


def test_a_start_reads_what_its_workflow_needs_only_at_its_own_projects_content_version(
    api_world: ApiWorld,
) -> None:
    """Spec: security review M-3 and Sol's P1 on 5beabbda8: what a start's Workflow needs is
    read at a content version of the start's own project only, so another project's existing
    content version is refused as an absent one is, by the start and by its decision."""
    world = api_world
    b = _project_b(world)
    own = facts_of(world.thread_body)["bindings"]
    assert isinstance(own, dict)
    absent = f"{CollectionId.generate()}@{'0' * 40}"
    threads = f"/api/projects/{b['project_id']}/threads"
    for content_version in (str(own["content_version"]), absent):
        bindings: JsonValue = {
            "content_version": content_version,
            "corpus_version": None,
            "subject": None,
        }
        question: JsonValue = {"workflow": b["workflow"], "bindings": bindings}
        start = _start_body(world, workflow=b["workflow"], bindings=bindings, settings=None)
        for answer in (
            world.client.post(f"{threads}/start-decision", json=question, headers=world.headers),
            world.client.post(threads, json=start, headers=world.headers),
        ):
            assert answer.status_code == 422, answer.text
            assert at(answer.json(), "details", "field") == "bindings.content_version"


def test_a_start_reads_no_workflow_before_its_project_and_reference_admit_it(
    api_world: ApiWorld,
) -> None:
    """Spec: security review M-3, inherited fault Sol found on 5beabbda8: a start's Workflow is
    read only once the caller may read the project and the Workflow is the project's, so
    another project's private Workflow and one that doesn't exist answer alike, for a member
    and for someone outside the project."""
    world = api_world
    b = _project_b(world)
    missing = f"{ItemId.generate()}@{'a' * 40}"
    url = f"/api/projects/{world.project_id}/threads"
    for workflow in (b["workflow"], missing):
        _assert_foreign(
            world.client.post(
                url, json=_start_body(world, workflow=workflow), headers=world.headers
            )
        )
    outsider, _ = signed_in_invitee(
        world.client, world.headers, "cai.outsider@example.invalid", "Cai Outsider"
    )
    answers = {
        workflow: world.client.post(
            url, json=_start_body(world, workflow=workflow), headers=outsider
        )
        for workflow in (b["workflow"], missing)
    }
    refused = {(answer.status_code, at(answer.json(), "code")) for answer in answers.values()}
    assert len(refused) == 1, {workflow: answer.text for workflow, answer in answers.items()}


def test_fork_and_attaching_a_workflow_refuse_another_projects_workflow(
    api_world: ApiWorld,
) -> None:
    world = api_world
    b = _project_b(world)

    _assert_foreign(
        world.client.post(
            f"/api/threads/{world.thread_id}/fork",
            json={
                "at_entry": 1,
                "title": "Fork",
                "bindings": None,
                "workflow": b["workflow"],
                "continue_with_step": None,
                "client_request_id": "fork-foreign",
            },
            headers=world.headers,
        )
    )
    free = _json(
        world.client.post(
            f"/api/projects/{world.project_id}/threads",
            json=_start_body(world),
            headers=world.headers,
        ),
        201,
    )
    _assert_foreign(
        world.client.post(
            f"/api/threads/{free['thread_id']}/workflow-actions",
            json={
                "event": "started",
                "step_key": None,
                "workflow": b["workflow"],
                "expected_last_entry_number": through_entry(free),
            },
            headers=world.headers,
        )
    )


def test_settings_and_ad_hoc_steps_refuse_another_projects_items(api_world: ApiWorld) -> None:
    world = api_world
    b = _project_b(world)
    thread = world.thread_body
    settings = facts_of(thread)["settings"]
    assert isinstance(settings, dict)

    _assert_foreign(
        world.client.patch(
            f"/api/threads/{world.thread_id}/settings",
            json={
                "expected_last_entry_number": through_entry(thread),
                "settings": {**settings, "agent_instructions": b["prompt"]},
                "bindings": facts_of(thread)["bindings"],
            },
            headers=world.headers,
        )
    )
    _assert_foreign(
        world.client.post(
            f"/api/threads/{world.thread_id}/turns",
            json={
                "kind": "step",
                "step_key": None,
                "step": b["step"],
                "input_entries": {},
                "client_request_id": "turn-foreign",
            },
            headers=world.headers,
        )
    )


def test_mcp_tools_refuse_another_projects_documents_and_segments(api_world: ApiWorld) -> None:
    world = api_world
    b = _project_b(world)
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        mcp = start["mcp"]
        assert isinstance(mcp, dict)
        token = str(mcp["token"])
        accept_turn(connector, start)

        for reference in (b["document"], b["segment"]):
            read = _tool(world, token, "read_source_text", {"reference": reference})
            assert _problem_code(read) == "resource_not_found"
            assert at(read, "structuredContent", "problem", "details", "resource_kind") == FOREIGN
        own = _tool(world, token, "read_source_text", {"reference": "1/1"})
        assert own["isError"] is False, own

        submitted = _tool(
            world,
            token,
            "submit_annotations",
            {
                "document": b["document"],
                "annotations": [{"segment_path": "head", "quote": "Ortwin", "label": "person"}],
            },
        )
        assert _problem_code(submitted) == "resource_not_found"
        assert at(submitted, "structuredContent", "problem", "details", "resource_kind") == FOREIGN


def test_item_usages_refuses_foreign_reference_without_recording_its_metadata(
    api_world: ApiWorld,
) -> None:
    """Spec: S2 amendment: a foreign exact ref is refused and no metadata reaches the log."""
    world = api_world
    foreign = _project_b(world)
    settings = facts_of(world.thread_body)["settings"]
    assert isinstance(settings, dict)
    body = _start_body(
        world,
        settings={
            **settings,
            "reply_tools": {"dmw": ["item_usages"], "skill_servers": [], "agent_skills": []},
        },
    )
    thread = _json(
        world.client.post(
            f"/api/projects/{world.project_id}/threads", json=body, headers=world.headers
        ),
        201,
    )
    world = replace(world, thread_body=thread)
    _json(
        world.client.post(
            f"/api/threads/{world.thread_id}/messages",
            json={"text": "Inspect the process.", "client_message_id": "inspect"},
            headers=world.headers,
        ),
        201,
    )
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        result = _tool(world, token, "item_usages", {"ref": foreign["prompt"]})
        entries = _json(
            world.client.get(
                f"/api/threads/{world.thread_id}/entries",
                params={"after": 0},
                headers=world.headers,
            )
        )["entries"]
        assert isinstance(entries, list)
        call = next(
            at(entry, "payload") for entry in entries if at(entry, "payload", "kind") == "tool_call"
        )
        assert at(call, "result_summary") == {
            "problem": {"code": "resource_not_found", "detail": "Resource not found"}
        }
        assert isinstance(call, dict)
        assert "summary" not in call
        assert at(call, "references_read") == []
        assert at(call, "outcome") == "resource_not_found"
        assert _problem_code(result) == "resource_not_found"


def test_a_message_cannot_mention_an_entry_of_another_projects_thread(
    api_world: ApiWorld,
) -> None:
    """Security review L-5: a mention confirms nothing outside the Thread's project."""
    world = api_world
    b = _project_b(world)
    thread_b = _json(
        world.client.post(
            f"/api/projects/{b['project_id']}/threads",
            json=_start_body(
                world,
                bindings={
                    "content_version": b["content_version"],
                    "corpus_version": b["corpus_version"],
                    "subject": None,
                },
            ),
            headers=world.headers,
        ),
        201,
    )
    messages = f"/api/threads/{world.thread_id}/messages"

    def mention(thread_id: object, key: str) -> Response:
        return world.client.post(
            messages,
            json={
                "text": "See that entry.",
                "mentions": [{"kind": "entry", "entry": f"{thread_id}#1"}],
                "client_message_id": key,
            },
            headers=world.headers,
        )

    foreign = mention(thread_b["thread_id"], "mention-foreign")
    assert foreign.status_code == 404, foreign.text
    assert at(foreign.json(), "details", "resource_kind") == "entry"
    assert mention(world.thread_id, "mention-own").status_code == 201
