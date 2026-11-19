"""Runs that show where a step may be skipped and where a review is deferred, for the sandbox's
walk before ADR-0047's deploy (the orchestrator, 19 Nov 17:35), staged for `just sandbox walk`.

    python -m tests.e2e.skip_states_world --sandbox-stage

Stages, through every real module and a fake connector, with no LLM:
- "needed": the annotation step waits to run and the review after it needs what it delivers:
  Skip is not offered;
- "failed": the same, its agent turn failed: Skip is still offered (until D2 is built);
- "deferred": the child Run of a batch that leaves its reviews for the end: its review is passed
  over and hands on the marks it reviewed (cut 1b), so the acceptance step after it, which
  reads the review's result as the library's Workflows do, has its input and takes the review
  up: it reads deferred;
- "batch": that batch.
The stage's administrator, Ada Fictional, hosts every Run. Fictional people and texts only.
"""

from __future__ import annotations

import sys
import time
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import StepContent
from dmw.kernel.json_forms import compact_json_text
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import (
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.e2e.run_actions_world import ANNOTATIONS, _started
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at, facts_of, step_progress
from tests.threads.batch_support import REVIEW_OUTPUT_STEP
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Callable

    from fastapi.testclient import TestClient
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld

ACCEPT_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Accept the marks",
            "description": "A curator accepts the fictional marks, or rejects them.",
            "instructions": "Accept the marks, or reject them with a reason.",
            "inputs": {"result": {"accepts": ["annotations"], "required": True}},
            "response": {"kind": "decide_results", "input": "result"},
        },
    }
)
SETTLE_SECONDS: Final = 60


class _ChangeSet:
    """The change set `build_api_world` proposes: items committed onto it, each found by its
    reference, which the Runs read at its head."""

    def __init__(self, client: TestClient, world: ApiWorld) -> None:
        self._client = client
        self._world = world
        response = client.get(
            f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers
        )
        assert response.status_code == 200, response.text
        listed: list[JsonValue] = response.json()
        (made,) = (
            item for item in listed if at(item, "title") == "Add the fictional annotation Workflow"
        )
        self.change_set_id = str(at(made, "change_set_id"))
        self.view = _ok(
            client.get(f"/api/content/change-sets/{self.change_set_id}", headers=world.headers)
        )

    def refs(self, kind: str) -> set[str]:
        items = self.view["items"]
        assert isinstance(items, list)
        return {str(at(item, "new")) for item in items if at(item, "kind") == kind}

    def create(self, kind: str, content: JsonValue) -> str:
        before = self.refs(kind)
        self.view = _ok(
            self._client.post(
                f"/api/content/change-sets/{self.change_set_id}/commits",
                json={
                    "expected_head": self.view["head"],
                    "edits": [{"operation": "create", "content": content}],
                },
                headers=self._world.headers,
            )
        )
        (made,) = self.refs(kind) - before
        return made

    def version(self) -> str:
        content = _ok(
            self._client.get(
                f"/api/projects/{self._world.project_id}/content", headers=self._world.headers
            )
        )
        return f"{content['collection_id']}@{self.view['head']}"


def _workflow(name: str, steps: list[tuple[str, str, JsonValue]]) -> JsonValue:
    return {
        "kind": "workflow",
        "name": name,
        "description": "Marks the people and places of one fictional entry, then more.",
        "structure": {"kind": "sequence"},
        "exports": {},
        "derived_from": None,
        "steps": [
            {
                "key": key,
                "step": step,
                "role": "main",
                "start": "automatic",
                "input_bindings": bound,
            }
            for key, step, bound in steps
        ],
    }


def _failed(world: ApiWorld, connector: WebSocketTestSession, thread_id: str) -> None:
    """Attach the Run; its agent turn fails; the host saves it again."""
    _ok(
        world.client.post(
            f"/api/threads/{thread_id}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
    )
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    accept_turn(connector, start)
    connector.send_text(
        message("turn.finished", finished_payload(str(start["turn_id"]), outcome="failed"))
    )
    receive_until(connector, "turn.finished.ack")
    _ok(world.client.post(f"/api/threads/{thread_id}/detach", headers=world.headers))


def _deferred(
    world: ApiWorld, connector: WebSocketTestSession, workflow: str, version: str
) -> tuple[str, str]:
    """A batch over the world's one entry that leaves reviews for the end; its child's agent
    submits its marks and finishes, the batch passes the review over, and the acceptance step
    waits."""
    facts = facts_of(world.thread_body)
    bindings = facts["bindings"]
    assert isinstance(bindings, dict)
    planned = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/batches",
            json={
                "title": "Mark the fictional entries",
                "workflow": workflow,
                "content_version": version,
                "corpus_version": bindings["corpus_version"],
                "scope": {"corpus": "bound"},
                "settings": {
                    "concurrency": 1,
                    "human_steps": "skip",
                    "change_sets": {"mode": "per_item"},
                },
                "thread_settings": facts["settings"],
                "connector_id": world.connector_id,
                "client_request_id": "skip-states-batch",
            },
            headers=world.headers,
        ),
        201,
    )
    batch_id = str(planned["batch_id"])
    _ok(world.client.post(f"/api/batches/{batch_id}/start", headers=world.headers))
    start = receive_until(connector, "turn.start")["payload"]
    assert isinstance(start, dict)
    accept_turn(connector, start)
    submitted = _tool(
        world,
        str(at(start, "mcp", "token")),
        "submit_annotations",
        {
            "annotations": [
                {"segment_path": path, "quote": words, "label": label}
                for path, words, label in ANNOTATIONS
            ]
        },
    )
    assert submitted["isError"] is False, submitted
    connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
    receive_until(connector, "turn.finished.ack")
    child = _waiting_child(world, batch_id)
    return batch_id, child


def items_until[T](
    world: ApiWorld, batch_id: str, found: Callable[[list[JsonValue]], T | None], what: str
) -> T:
    """What `found` reads in the batch's items, once it reads something: the staging client
    exposes no notification of a batch's background round."""
    deadline = time.monotonic() + SETTLE_SECONDS
    items: list[JsonValue] = []
    while time.monotonic() < deadline:
        items = world.client.get(f"/api/batches/{batch_id}/items", headers=world.headers).json()
        if (value := found(items)) is not None:
            return value
        time.sleep(0.5)
    message_text = f"{what} did not happen in time: {items}"
    raise AssertionError(message_text)


def _waiting_child(world: ApiWorld, batch_id: str) -> str:
    """The batch's child, once its review is passed over."""

    def passed_over(items: list[JsonValue]) -> str | None:
        child = at(items[0], "thread_id") if items else None
        if child is None:
            return None
        overview = _ok(world.client.get(f"/api/threads/{child}", headers=world.headers))
        return str(child) if step_progress(overview).get("review") == "skipped" else None

    return items_until(world, batch_id, passed_over, "The batch's passing its child's review over")


def _stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    ada = administrator(world)
    client.cookies.clear()
    change_set = _ChangeSet(client, world)
    (annotate,) = change_set.refs("step")
    review = change_set.create("step", REVIEW_OUTPUT_STEP.model_dump(mode="json"))
    accept = change_set.create("step", ACCEPT_STEP.model_dump(mode="json"))
    reviewed: JsonValue = {"annotations": {"from_step": "annotate", "part": "result"}}
    needed_workflow = change_set.create(
        "workflow",
        _workflow(
            "Annotate, then review",
            [("annotate", annotate, {}), ("review", review, reviewed)],
        ),
    )
    batch_workflow = change_set.create(
        "workflow",
        _workflow(
            "Annotate, review and accept",
            [
                ("annotate", annotate, {}),
                ("review", review, reviewed),
                ("accept", accept, {"result": {"from_step": "review", "part": "result"}}),
            ],
        ),
    )
    version = change_set.version()
    needed = _started(
        client,
        world,
        key="needed",
        title="A step the review needs",
        workflow=needed_workflow,
        version=version,
    )
    failed = _started(
        client,
        world,
        key="failed",
        title="A step that failed",
        workflow=needed_workflow,
        version=version,
    )
    with connected_connector(world) as connector:
        _failed(world, connector, failed)
        batch, deferred = _deferred(world, connector, batch_workflow, version)
    pages = {
        "needed": f"/threads/{needed}",
        "failed": f"/threads/{failed}",
        "deferred": f"/threads/{deferred}",
        "batch": f"/batches/{batch}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the Runs
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_in_process(_stage))
