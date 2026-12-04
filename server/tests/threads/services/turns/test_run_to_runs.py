"""A run to a step with typed values (PC-3) over the stored log: a value module B refuses
writes nothing, and the values written with the run reach the step's turn even when the
server stops between writing the run and deciding on it. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent, StepContent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.services.turns.runner import Runner
from tests.support import at, each
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.workflow_event_entries import StepAction
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NOTE: Final = "Valdoria's fictional harbour master signs each register twice."


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _started(world: World) -> ThreadId:
    """A Thread whose one step, on request, reads a typed text value `note`."""
    proposal = Proposal(world)
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Comment", text="Comment on this note: {note}")
    )
    step = await proposal.add(
        StepContent.model_validate(
            {
                "kind": "step",
                "definition": {
                    "kind": "agent",
                    "name": "Comment on a note",
                    "description": "Comments on a note a participant gives.",
                    "prompt": prompt,
                    "placeholders": {"note": {"source": "input", "input": "note"}},
                    "inputs": {"note": {"accepts": ["text"], "required": False}},
                    "skills": [],
                    "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
                    "output": {"kind": "text"},
                    "session": {"mode": "isolated"},
                    "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                    "requirements": [{"capability": "text", "equals": True}],
                    "limits": None,
                },
            }
        )
    )
    pipeline = await proposal.add(workflow([use("comment", step, start="on_request")]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Run to a fictional note",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    return loaded.thread.thread_id


async def _run_to(world: World, thread_id: ThreadId, values: dict[str, str]) -> None:
    view = (await world.threads.runner.load(thread_id)).view
    await world.threads.hosting.workflow_action(
        thread_id,
        event=WorkflowEventKind.RUN_TO,
        step_key="comment",
        expected_last_entry=view.last_number,
        actor=world.host,
        input_values=values,
    )


async def test_a_value_the_step_does_not_take_refuses_the_run_and_writes_nothing(
    world: World,
) -> None:
    thread_id = await _started(world)
    before = (await world.threads.runner.load(thread_id)).view.last_number
    with pytest.raises(DmwError) as refused:
        await _run_to(world, thread_id, {"colour": "blue"})
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["rule"] == "unknown_input"
    after = (await world.threads.runner.load(thread_id)).view
    assert after.last_number == before, "no run entry, no turn"
    assert after.run_to is None


async def test_a_restart_right_after_the_run_is_written_requests_the_step_with_its_values(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    thread_id = await _started(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)

        async def stopped(runner: Runner, _: ThreadId) -> None:
            """The server stops after writing the run, before the runner decides on it."""
            del runner

        monkeypatch.setattr(Runner, "advance", stopped)
        await _run_to(world, thread_id, {"note": NOTE})
        await world.threads.wakes.settled()  # the woken advance met the stopped server
        assert not socket.of_type("turn.start")
        monkeypatch.undo()  # the restarted server's runner decides again

    restarted = world.restarted()
    world.threads = restarted
    async with connected(world) as socket:
        await restarted.recover()
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        assert any(NOTE in str(block) for block in each(start, "input"))

    path = (await restarted.runner.load(thread_id)).path
    (requested,) = [
        entry.payload for entry in path if isinstance(entry.payload, TurnRequestedPayload)
    ]
    assert (requested.step_key, requested.input_values) == ("comment", {"note": NOTE})


@pytest.mark.parametrize(
    "event", [WorkflowEventKind.SKIPPED, WorkflowEventKind.RUN_TO, WorkflowEventKind.LEFT]
)
async def test_a_closed_run_takes_no_workflow_action(world: World, event: StepAction) -> None:
    """Spec: threads.md T-8, a closed Run is read-only: its host skips, runs to and leaves
    nothing there either (W-22 landing 3, found by the slice 2 survey)."""
    thread_id = await _started(world)
    await world.threads.hosting.close(thread_id, world.host, actor_administers_project=False)
    view = (await world.threads.runner.load(thread_id)).view

    with pytest.raises(DmwError) as refused:
        await world.threads.hosting.workflow_action(
            thread_id,
            event=event,
            step_key=None if event is WorkflowEventKind.LEFT else "comment",
            expected_last_entry=view.last_number,
            actor=world.host,
        )

    assert refused.value.code is ErrorCode.THREAD_NOT_LIVE
    assert (await world.threads.runner.load(thread_id)).view.last_number == view.last_number
