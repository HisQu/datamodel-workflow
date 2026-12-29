"""Spec: workflows.md E-4: a step reads earlier outputs that its Run's own project stored; any
other reference reads as a missing one, and the step does not run. Imported Runs, whose
bindings no start checked, and plan units, over a disposable MongoDB with a fake connector.
Fictional data only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.ids import ProjectId, ThreadId, TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads import RecordedThread
from dmw.threads.batches.domain.states import BatchItemState
from dmw.threads.domain.entries import SYSTEM_AUTHOR, ProblemPayload, ThreadEntry
from dmw.threads.domain.turn_entries import (
    InstanceDataSet,
    InstanceEvidence,
    InstanceStatement,
    StepOutputPayload,
)
from dmw.threads.persistence.entries import stored_entry
from tests.support import at
from tests.threads.batch_support import settle, started_turns
from tests.threads.batches.test_plan_executor import RDFS_LABEL, planned, submit, unit_pipeline
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal
from tests.threads.services.thread_actions.test_thread_import import _recording, _request
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NAME: Final = "Ada of Elsewhy"
UNAVAILABLE: Final = {"reason": "earlier_results_unavailable"}


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def instance_data(world: World, name: str) -> InstanceDataSet:
    """One fictional person named `name`, said by the world's document."""
    return InstanceDataSet(
        output_kind="instance_data",
        document=str(world.document),
        model=world.bindings.content_version,
        statements=(
            InstanceStatement(
                triples=(f'<urn:dmw:entity:person> <{RDFS_LABEL}> "{name}" .',),
                evidence=(
                    InstanceEvidence(
                        segment=f"{world.document}#head", start=0, end=16, quote="Ortwin Fabelmann"
                    ),
                ),
                note="",
            ),
        ),
    )


async def store_output(world: World, project_id: ProjectId, name: str) -> str:
    """A step's output in a Run of `project_id`, as its log stores it; its reference."""
    turn_id = TurnId.generate()
    entry = ThreadEntry(
        thread_id=str(ThreadId.generate()),
        number=3,
        at=datetime.now(UTC),
        author=SYSTEM_AUTHOR,
        payload=StepOutputPayload(
            kind="step_output",
            turn_id=str(turn_id),
            part="result",
            output=instance_data(world, name),
        ),
    )
    await world.threads.storage.entries.insert(
        stored_entry(
            entry, project_id=project_id, idempotency_key=None, search_text=None, turn_id=turn_id
        )
    )
    return f"{entry.thread_id}#{entry.number}"


async def _imported_with(world: World, *outputs: str) -> list[ThreadId]:
    """One saved example per output, whose recording binds it as an earlier result."""
    proposal = Proposal(world)
    pipeline = await unit_pipeline(proposal, review=False)
    version = await proposal.merge()
    recorded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Read a fictional earlier part",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="recorded",
    )
    recording = (await _recording(world, recorded)).model_dump(mode="json")
    imported = []
    for output in outputs:
        recording["entries"][0]["payload"]["bindings"]["context_outputs"] = [output]
        loaded = await world.threads.imports.import_recording(
            _request(world, recorded, RecordedThread.model_validate(recording))
        )
        assert loaded.view.bindings.context_outputs == (output,)
        imported.append(loaded.thread.thread_id)
    return imported


async def test_an_earlier_output_of_the_runs_project_fills_the_prompt(world: World) -> None:
    (run,) = await _imported_with(world, await store_output(world, world.project_id, NAME))

    parts = await world.threads.reads.prompt_parts(run, "extract")

    assert parts.prompt is not None
    assert NAME in parts.prompt


async def test_another_projects_output_reads_as_a_missing_one(world: World) -> None:
    elsewhere = await store_output(world, ProjectId.generate(), NAME)
    missing = f"{ThreadId.generate()}#3"
    message = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional Run without an output",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="no-output",
    )
    no_output = f"{message.thread.thread_id}#1"

    problems = []
    for run in await _imported_with(world, elsewhere, missing, no_output):
        parts = await world.threads.reads.prompt_parts(run, "extract")
        by_name = {part.use.placeholder: part for part in parts.parts}
        earlier = by_name["earlier"]
        assert (earlier.text, earlier.use.references_read, parts.prompt) == (None, (), None)
        assert by_name["document"].text, "the parts that read nothing else stay"
        assert earlier.problem is not None
        problems.append(earlier.problem)

    assert problems == [problems[0]] * 3, "nothing tells one from the other"
    assert problems[0].details == UNAVAILABLE


async def test_a_run_that_names_another_projects_output_sends_no_turn(world: World) -> None:
    (run,) = await _imported_with(world, await store_output(world, ProjectId.generate(), NAME))

    async def decided() -> LoadedThread | None:
        loaded = await world.threads.runner.load(run)
        kinds = {entry.payload.kind for entry in loaded.path}
        return loaded if kinds & {"problem", "turn_requested"} else None

    async with connected(world) as socket:
        await world.threads.hosting.attach(run, world.connector_id, world.host)
        loaded = await wait_until(decided, "the step to be requested or refused")
        await settle(world, socket)
        assert started_turns(socket) == []

    (problem,) = [e.payload for e in loaded.path if isinstance(e.payload, ProblemPayload)]
    assert problem.problem.details == UNAVAILABLE
    assert NAME not in str([entry.model_dump(mode="json") for entry in loaded.path])


async def test_a_unit_whose_earlier_part_is_another_projects_starts_no_run(world: World) -> None:
    batch = await planned(world)
    storage = world.threads.batches.storage
    async with connected(world) as socket:
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        await world.threads.batches.controls.pause(batch.batch_id, world.host)
        first = ThreadId.parse(str(at(started_turns(socket)[0], "thread_id")))
        await submit(world, socket, started_turns(socket)[0])
        await world.connection.document_collection("threads_entries").update_many(
            {"thread_id": first.value}, {"$set": {"project_id": ProjectId.generate().value}}
        )

        await world.threads.batches.controls.resume(batch.batch_id, world.host)
        await world.threads.batches.scheduler.sweep()

        items = await storage.items.all_of(batch.batch_id)
        assert (items[1].state, items[1].thread_id) == (BatchItemState.FAILED, None)
        assert items[1].problem is not None
        assert items[1].problem.details == UNAVAILABLE
