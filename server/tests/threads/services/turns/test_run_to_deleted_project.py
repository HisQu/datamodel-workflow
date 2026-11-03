"""A run to a step in a project deleted midway holds between its decisions (F121): the runner
asks before each decision, so a deletion right after the first step's skip writes no second
skip, and the run goes on after the restore. The acceptance check's witness, over a stored
three-step Workflow. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import PromptContent, StepContent
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.services.turns.runner import Runner
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.services.thread_log.log import EntryDraft
    from dmw.threads.services.turns.runner_parts import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _three_steps(world: World) -> ThreadId:
    """Steps `first`, `second` and `last`, each on request, none reading another's output:
    a run to `last` skips the other two on its way."""
    proposal = Proposal(world)
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Note", text="Write one fictional harbour note.")
    )
    step = await proposal.add(
        StepContent.model_validate(
            {
                "kind": "step",
                "definition": {
                    "kind": "agent",
                    "name": "Write a note",
                    "description": "Writes one fictional note.",
                    "prompt": prompt,
                    "placeholders": {},
                    "inputs": {},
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
    pipeline = await proposal.add(
        workflow(
            [
                use("first", step, start="on_request"),
                use("second", step, start="on_request"),
                use("last", step, start="on_request"),
            ]
        )
    )
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Run to the last fictional note",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    return loaded.thread.thread_id


def _skips(entries: list[ThreadEntry]) -> list[str]:
    return [
        str(entry.payload.step_key)
        for entry in entries
        if isinstance(entry.payload, WorkflowEventPayload)
        and entry.payload.event is WorkflowEventKind.SKIPPED
    ]


async def test_a_deletion_between_two_decisions_holds_the_rest_of_the_run(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    thread_id = await _three_steps(world)
    real_record = Runner.record

    async def deleted_after_the_first_skip(
        runner: Runner, loaded: LoadedThread, draft: EntryDraft
    ) -> ThreadEntry:
        """The real write; the project's deletion commits right after the first skip."""
        entry = await real_record(runner, loaded, draft)
        if _skips([entry]):
            world.removed_projects.removed.add(world.project_id)
        return entry

    monkeypatch.setattr(Runner, "record", deleted_after_the_first_skip)
    view = (await world.threads.runner.load(thread_id)).view
    await world.threads.hosting.workflow_action(
        thread_id,
        event=WorkflowEventKind.RUN_TO,
        step_key="last",
        expected_last_entry=view.last_number,
        actor=world.host,
    )
    await world.threads.runner.settled()  # the run is decided after its answer
    path = list((await world.threads.runner.load(thread_id)).path)
    assert _skips(path) == ["first"], "nothing more is decided once the project is deleted"

    monkeypatch.undo()
    world.removed_projects.removed.clear()
    await world.threads.runner.advance(thread_id)
    path = list((await world.threads.runner.load(thread_id)).path)
    assert _skips(path) == ["first", "second"], "the restored run goes on"
