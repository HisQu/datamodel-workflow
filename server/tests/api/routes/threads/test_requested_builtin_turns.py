"""Spec (threads.md T-7, processes.md P-3; the Workflow redesign's Extraction root, whose
`run_units` starts on request): a built-in tool step a person runs over HTTP is claimed and
run by that request, as a step the runner requests itself is in the advance that
requests it. Nothing else may be needed to start it: no later entry, no connector, no
background sweep (which takes over only claims whose lease ran out). MongoDB; a fictional
project, through the app's own routes. The app's one-off startup recovery advances every
open Thread, which would also run a request it met, so the Run is started only once that
recovery has finished (a test-only barrier around `ThreadsModule.recover`).

A Run whose first step is a built-in is the other way round (#281, F1): its start decides
that step and answers; the built-in runs right after, woken, never in the start's request,
so a long one (an import) never holds the start up to the gateway's timeout."""

from __future__ import annotations

import asyncio
import threading
import time
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.threads import ThreadsModule
from dmw.threads.services.tool_turns.builtin_tools import BuiltinToolRunner
from tests.api.threads_setup import SERVER_ORIGIN, ApiWorld, _new, _ok, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.e2e.run_actions_world import _started
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId

pytestmark = pytest.mark.mongo_integration

RECOVERY_SECONDS: Final = 60
"""How long the app may take to finish its startup recovery."""
HOLD_SECONDS: Final = 30
"""How long a held built-in waits at most for the test to let it run."""


@pytest.fixture
def api_world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ApiWorld]:
    """The app, once its startup recovery has advanced every open Thread."""
    recovered = threading.Event()
    recover = ThreadsModule.recover

    async def recover_then_tell(module: ThreadsModule) -> None:
        await recover(module)
        recovered.set()

    monkeypatch.setattr(ThreadsModule, "recover", recover_then_tell)
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
        ),
    )
    try:
        with TestClient(create_app(settings)) as client:
            world = build_api_world(client)
            assert recovered.wait(RECOVERY_SECONDS), "the app's startup recovery never finished"
            yield world
    finally:
        release_test_database(settings)


def _checks_on_request(world: ApiWorld, start: str = "on_request") -> tuple[str, str]:
    """A Workflow whose one step runs the built-in checks on the bound model version, only
    when asked (or as soon as the Run starts, with `start="automatic"`); and the content
    version holding it."""
    client = world.client
    step: JsonValue = {
        "kind": "step",
        "definition": {
            "kind": "tool",
            "name": "Run the checks",
            "description": "",
            "tool": "builtin:run_checks@1",
            "inputs": {},
            "input_slots": {},
            "parameters": {},
            "propose": None,
            "requirements": [],
            "limits": None,
        },
    }
    view = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={
                "title": "Add the fictional checks on request",
                "edits": [{"operation": "create", "content": step}],
            },
            headers=world.headers,
        ),
        201,
    )
    workflow: JsonValue = {
        "kind": "workflow",
        "name": "Check on request",
        "description": "Runs the checks when asked.",
        "structure": {"kind": "sequence"},
        "exports": {},
        "derived_from": None,
        "steps": [
            {
                "key": "checks",
                "step": _new(view, "step"),
                "role": "main",
                "start": start,
                "input_bindings": {},
            }
        ],
    }
    change_set = view["change_set"]
    assert isinstance(change_set, dict)
    view = _ok(
        client.post(
            f"/api/content/change-sets/{change_set['change_set_id']}/commits",
            json={
                "expected_head": view["head"],
                "edits": [{"operation": "create", "content": workflow}],
            },
            headers=world.headers,
        )
    )
    content = _ok(client.get(f"/api/projects/{world.project_id}/content", headers=world.headers))
    return _new(view, "workflow"), f"{content['collection_id']}@{view['head']}"


def _run(world: ApiWorld, thread_id: str, step_key: str, key: str) -> JsonValue:
    """Run the step over HTTP; its tool turn's result entry as soon as the request returned,
    `None` if there is none yet."""
    requested = world.client.post(
        f"/api/threads/{thread_id}/turns",
        json={"kind": "step", "step_key": step_key, "client_request_id": key},
        headers=world.headers,
    )
    assert requested.status_code == 201, requested.text
    turn_id = at(requested.json(), "payload", "turn_id")
    finished = [
        payload
        for payload in _finished_tool_turns(world, thread_id)
        if payload["turn_id"] == turn_id
    ]
    return finished[0] if finished else None


def _finished_tool_turns(world: ApiWorld, thread_id: str) -> list[dict[str, JsonValue]]:
    entries: list[JsonValue] = world.client.get(
        f"/api/threads/{thread_id}/entries", params={"after": 0}, headers=world.headers
    ).json()["entries"]
    return [
        payload
        for payload in (at(entry, "payload") for entry in entries)
        if isinstance(payload, dict) and payload.get("kind") == "tool_turn_finished"
    ]


def test_a_built_in_step_run_over_http_runs_with_its_request(api_world: ApiWorld) -> None:
    """The request itself claims and runs the built-in: its result is there when the request
    returns, with no wait for anything else. Twice, one after the other: a person's run of a
    step that already ran is a request too."""
    world = api_world
    workflow, version = _checks_on_request(world)
    thread_id = _started(
        world.client,
        world,
        key="checks",
        title="Check on request",
        workflow=workflow,
        version=version,
    )

    for key in ("run-the-checks", "run-the-checks-again"):
        finished = _run(world, thread_id, "checks", key)
        assert finished is not None, f"{key}: the request returned with its built-in not run"
        assert at(finished, "outcome") == "completed", finished


def test_a_run_whose_first_step_is_a_built_in_answers_before_it_runs(
    api_world: ApiWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The built-in is held until the start has answered; the start must not wait for it,
    and its result follows with nothing else asked."""
    world = api_world
    workflow, version = _checks_on_request(world, start="automatic")
    release = threading.Event()
    run_queued = BuiltinToolRunner.run_queued

    async def held(runner: BuiltinToolRunner, thread_id: ThreadId) -> bool:
        await asyncio.to_thread(release.wait, HOLD_SECONDS)
        return await run_queued(runner, thread_id)

    monkeypatch.setattr(BuiltinToolRunner, "run_queued", held)
    asked = time.monotonic()
    thread_id = _started(
        world.client, world, key="auto", title="Check at once", workflow=workflow, version=version
    )
    answered = time.monotonic() - asked

    assert answered < HOLD_SECONDS, "the start waited for its built-in step"
    assert _finished_tool_turns(world, thread_id) == []
    release.set()
    deadline = time.monotonic() + HOLD_SECONDS
    while not (finished := _finished_tool_turns(world, thread_id)):
        assert time.monotonic() < deadline, "the built-in never ran after the start"
        time.sleep(0.05)
    assert at(finished[0], "outcome") == "completed", finished
