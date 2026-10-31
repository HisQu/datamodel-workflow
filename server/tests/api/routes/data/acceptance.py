"""A curator decides a result over HTTP, in its acceptance step (ADR-0026 slice 3a): the
project gets a fictional "Accept the knowledge data", the result's review is opened, and
its step answered. Route tests that need an accepted result use this, as the web app does.
Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    BaseType,
    StepContent,
    WorkflowInputDeclaration,
    WorkflowPurpose,
)
from tests.api.test_pinned_library_reads import _merged
from tests.api.threads_setup import _new
from tests.threads.process_support import use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import TestClient

ACCEPT_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Accept the knowledge data",
            "description": "Curators decide the result.",
            "instructions": "Accept or reject it.",
            "inputs": {
                "result": {"accepts": ["annotations", "instance_data", "result"], "required": True}
            },
            "response": {"kind": "decide_results", "input": "result"},
        },
    }
)
_RESULT_INPUT: Final = WorkflowInputDeclaration.model_validate(
    {
        "name": "result",
        "accepts": [{"type": BaseType.RECORDED_RESULT.value}],
        "required": True,
        "label": "Result",
        "description": "The result to decide.",
        "destination": "accept.result",
    }
)


def add_acceptance_workflow(
    client: TestClient, headers: dict[str, str], project_id: str, curator_id: str
) -> None:
    """Merge a fictional "Accept the knowledge data" into the project's content."""
    step = _new(
        _merged(
            client,
            headers,
            project_id,
            curator_id,
            [{"operation": "create", "content": ACCEPT_STEP.model_dump(mode="json")}],
        ),
        "step",
    )
    shipped = workflow([use("accept", step)]).model_copy(
        update={"purpose": WorkflowPurpose.ACCEPT_RESULTS, "declared_inputs": (_RESULT_INPUT,)}
    )
    _merged(
        client,
        headers,
        project_id,
        curator_id,
        [{"operation": "create", "content": shipped.model_dump(mode="json")}],
    )


def decide_in_review(
    client: TestClient,
    headers: dict[str, str],
    source: str,
    *,
    choice: str = "accept",
    comment: str | None = None,
    key: str = "decide",
) -> dict[str, JsonValue]:
    """Open the result's review and answer its waiting step; the entry recorded."""
    thread, entry = source.split("#")
    number, _, revision = entry.partition("/r")
    query = f"?revision={revision}" if revision else ""
    opened = client.post(
        f"/api/knowledge-data/extractions/{thread}/{number}/review{query}", headers=headers
    )
    assert opened.status_code == 200, opened.text
    step: dict[str, JsonValue] = opened.json()
    review_thread = str(step["thread_id"])
    listed = client.get(f"/api/threads/{review_thread}/entries", headers=headers)
    assert listed.status_code == 200, listed.text
    requests = [
        item["number"]
        for item in listed.json()["entries"]
        if item["payload"]["kind"] == "human_step_requested"
        and item["payload"]["step_key"] == step["step_key"]
    ]
    answered = client.post(
        f"/api/threads/{review_thread}/human-inputs",
        json={
            "answers_entry": requests[-1],
            "choice": choice,
            "comment": comment,
            "client_request_id": f"{key}-{thread}-{number}-{revision or 0}",
        },
        headers=headers,
    )
    assert answered.status_code == 201, answered.text
    body: dict[str, JsonValue] = answered.json()
    return body
