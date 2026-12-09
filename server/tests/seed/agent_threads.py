"""An agent's Thread on a project, for tests that call DMW's MCP tools as an agent would,
without an LLM: the project's own one-step Workflow whose agent step may read the data model
and propose module changes, a paired fictional connector and a Thread on the latest version.
Fictional people only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import PromptContent
from tests.api.threads_setup import ApiWorld, _new, _ok, pair_connector
from tests.support import at
from tests.threads.fictional_threads import one_step_workflow
from tests.threads.services.mcp_calls.test_change_set_mcp_tools import _modelling_step

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

AGENT_TOOLS: Final = ("read_ontology_slice", "propose_change_set")


def agent_workflow(client: TestClient, headers: dict[str, str], project: str) -> str:
    """A prompt, an agent step that may read the data model and propose module changes, and a
    one-step Workflow, merged by the person `headers` signs in, who must curate those kinds
    (process changes self-merge); the Workflow's version reference."""
    prompt = PromptContent(
        kind="prompt",
        name="Improve the data model",
        text="Make the change the review asks for.",
        description="Asks the agent for the data model change a review asked for.",
    )
    view = _ok(
        client.post(
            f"/api/projects/{project}/content/change-sets",
            headers=headers,
            json={
                "title": "An agent step for data model changes",
                "edits": [{"operation": "create", "content": prompt.model_dump(mode="json")}],
            },
        ),
        201,
    )
    change_set = f"/api/content/change-sets/{at(view, 'change_set', 'change_set_id')}"
    for content in (
        lambda v: _modelling_step(
            _new(v, "prompt"),
            tools=AGENT_TOOLS,
            description="Reads the data model and proposes the change as a change set.",
        ),
        lambda v: one_step_workflow(_new(v, "step"), start="automatic"),
    ):
        view = _ok(
            client.post(
                f"{change_set}/commits",
                headers=headers,
                json={
                    "expected_head": view["head"],
                    "edits": [
                        {"operation": "create", "content": content(view).model_dump(mode="json")}
                    ],
                },
            )
        )
    merged = client.post(
        f"{change_set}/merge",
        json={"reviewed_head": view["head"], "reason": "Ours."},
        headers=headers,
    )
    assert merged.status_code == 200, merged.text
    return _new(view, "workflow")


def agent_thread(
    client: TestClient, headers: dict[str, str], project: str, workflow: str
) -> ApiWorld:
    """A connector paired by the person `headers` signs in, and their Thread following `workflow`
    on the project's latest version."""
    connector_id, private_key = pair_connector(client, headers)
    content = _ok(client.get(f"/api/projects/{project}/content", headers=headers))
    thread = _ok(
        client.post(
            f"/api/projects/{project}/threads",
            headers=headers,
            json={
                "title": "Improve the data model",
                "workflow": workflow,
                "bindings": {
                    "content_version": content["latest_version"],
                    "corpus_version": None,
                    "subject": None,
                },
                "settings": {
                    "route": {"kind": "agent", "agent_id": "fake", "model_id": None},
                    "step_routes": {},
                    "permission_profile": "dmw_tools_only",
                    "reply_tools": {"dmw": [], "skill_servers": [], "agent_skills": []},
                    "reply_item_kinds": [],
                    "agent_instructions": None,
                    "history_preamble": "full_history@1",
                },
                "client_request_id": "agent-thread",
            },
        ),
        201,
    )
    return ApiWorld(
        client=client,
        headers=headers,
        cookie="",  # the Thread helpers read neither browser field
        session_tag="",
        project_id=project,
        connector_id=connector_id,
        private_key=private_key,
        thread_body=thread,
    )
