"""Spec: threads.md T-16. The values a person gives a built-in tool's step are read by that tool's
own reader wherever they are given: at a start, a switch, a run to the step and the step's own run;
what it refuses is not stored. Words stored earlier are not checked again when the server starts
work with them. Over a disposable MongoDB; every address and key is made up."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.entries import ThreadStartedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.preparation.step_catalogue.upstream_import_catalogue import VERSION_INPUT
from tests.threads.batch_support import planned_batch, settle
from tests.threads.fictional_threads import NOTE_PROMPT, note_step, text_workflow
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, tool_step

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ADDRESS: Final = "https://ada:fictional@host.example/registers/ontology"
KEY: Final = "ghp_" + "a1B2" * 9


async def _start(world: World, workflow: str | None, version: str, value: str = "") -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional import",
        workflow=None if workflow is None else VersionRef.parse(workflow),
        bindings=world.bindings.model_copy(update={"content_version": version}),
        settings=world.settings(),
        actor=world.host,
        client_key=f"start {workflow} {value}",
        input_values={VERSION_INPUT: value} if value else None,
    )


async def test_a_built_in_tools_reader_reads_its_steps_values_wherever_a_person_gives_them(
    processes_world: World,
) -> None:
    world, given, host = processes_world, {VERSION_INPUT: ADDRESS}, processes_world.host
    threads, proposal = world.threads, Proposal(world)
    importing = tool_step(
        "builtin:import_upstream_modules@1",
        inputs={VERSION_INPUT: {"source": "input", "input": VERSION_INPUT}},
        input_slots={VERSION_INPUT: {"accepts": ["text"], "required": False}},
    )
    workflow = await proposal.add(text_workflow(await proposal.add(importing), VERSION_INPUT))
    version, target = str(await proposal.merge()), VersionRef.parse(workflow)
    free = (await _start(world, None, version)).thread.thread_id
    run = (await _start(world, workflow, version)).thread.thread_id
    ends = [(await threads.runner.load(each)).view.last_number for each in (free, run)]
    doors: list[Callable[[], Awaitable[object]]] = [
        lambda: _start(world, workflow, version, ADDRESS),
        lambda: threads.switches.switch(
            free, workflow=target, carried={}, values=given, expected_last_entry=ends[0], actor=host
        ),
        lambda: threads.hosting.workflow_action(
            run,
            event=WorkflowEventKind.RUN_TO,
            step_key="annotate",
            expected_last_entry=ends[1],
            actor=host,
            input_values=given,
        ),
        lambda: threads.conversation.request_turn(
            run,
            turn_kind=TurnKind.STEP,
            step_key="annotate",
            step=None,
            input_entries={},
            client_key="run",
            actor=host,
            input_values=given,
        ),
    ]
    for give in doors:
        with pytest.raises(DmwError) as refused:
            await give()
        assert refused.value.code is ErrorCode.REPOSITORY_REFERENCE_UNREADABLE

    listed = await threads.reads.list_threads(world.project_id, reader=host, limit=10)
    assert {each.thread_id for each in listed} == {str(free), str(run)}, "no Run"
    now = [(await threads.runner.load(each)).view.last_number for each in (free, run)]
    assert now == ends, "no entry"


async def test_work_planned_earlier_starts_with_the_words_stored_then(world: World) -> None:
    """A batch planned with a title and a value that hold a known key form, as one planned before
    such words were refused, starts its items; a fork the server makes keeps its Run's title."""
    corpus = CollectionVersionRef.parse(str(world.bindings.corpus_version))  # one document
    proposal = Proposal(world)
    step = await proposal.add(note_step(await proposal.add(NOTE_PROMPT)))
    workflow = VersionRef.parse(await proposal.add(text_workflow(step, "note")))
    version = await proposal.merge()
    threads = world.threads
    async with connected(world) as socket:
        batch = await planned_batch(
            world,
            corpus,
            workflow_version=(workflow, version),
            title=f"Notes {KEY}",
            child_inputs={"note": KEY},
        )
        await threads.batches.controls.start(batch.batch_id, world.host)
        await settle(world, socket)
        (item,) = await threads.batches.storage.items.all_of(batch.batch_id)
    assert item.problem is None
    assert item.thread_id is not None
    started = (await threads.runner.load(item.thread_id)).path[0].payload
    assert isinstance(started, ThreadStartedPayload)
    assert KEY in started.title
    assert started.input_values == {"annotate.note": KEY}

    fork = await threads.starts.fork(
        item.thread_id,
        project_id=world.project_id,
        at_entry=1,
        title=started.title,
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="rerun",
    )
    assert fork.thread.title == started.title
