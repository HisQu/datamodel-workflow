"""Spec: knowledge-data.md K-9 and K-9b, "One project": a reviewed ABox keeps the individuals of
its lineage's first result. Its base and root are results of the Run's project, or, where none
was recorded, outputs that project's log holds; a carried revision needs its record. Anything
else is refused as missing. Corrections answered through the real services over a disposable
MongoDB; fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import FORK_POINT_STEP, StepContent
from dmw.data import ExtractionFacts
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.entries import CorrectionBase, ProblemPayload
from tests.data.knowledge.test_lineages import _correction, _first
from tests.threads.preparation.test_earlier_results_of_the_project import (
    instance_data,
    store_output,
)
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.data import ExtractionRecord, ResultReference
    from dmw.threads.domain.turn_entries import RecordedProblem
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

REVIEW = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Correct the result",
            "description": "Review a fictional result.",
            "instructions": "Correct what is wrong.",
            "inputs": {"data": {"accepts": ["instance_data"], "required": True}},
            "response": {"kind": "review_output", "input": "data", "comment": "optional"},
        },
    }
)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _corrected(world: World, base: str) -> ExtractionFacts | RecordedProblem:
    """What a person's correction of `base` records: its facts, or the Run's problem entry."""
    proposal = Proposal(world)
    step = await proposal.add(REVIEW)
    from_fork: JsonValue = {"data": {"from_step": FORK_POINT_STEP, "part": "result"}}
    pipeline = await proposal.add(workflow([use("correct", step, from_fork)]))
    version = await proposal.merge()
    parent = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional Run",
        workflow=None,
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="parent",
    )
    corrected = instance_data(world, "Adelheid")
    fork = await world.threads.starts.fork(
        parent.thread.thread_id,
        project_id=world.project_id,
        at_entry=1,
        title="Correct knowledge data",
        bindings=None,
        workflow=VersionRef.parse(pipeline),
        continue_with_step="correct",
        actor=world.host,
        client_key="fork",
        correction_base=CorrectionBase(result_ref=base, output=corrected),
    )
    thread_id = fork.thread.thread_id
    if fork.view.open_human_step is None:
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="correct",
            step=None,
            input_entries={},
            client_key="review",
            actor=world.host,
        )
    asked = (await world.threads.runner.load(thread_id)).view.open_human_step
    assert asked is not None
    already = len(world.knowledge.recorded)
    await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=asked.request_entry,
        comment=None,
        choice=None,
        result=corrected,
        client_key="answer",
        actor=world.host,
    )
    if len(world.knowledge.recorded) > already:
        (facts,) = world.knowledge.recorded[already:]
        return facts
    path = (await world.threads.runner.load(thread_id)).path
    (problem,) = [entry.payload for entry in path if isinstance(entry.payload, ProblemPayload)]
    return problem.problem


def _refusal(corrected: ExtractionFacts | RecordedProblem, base: str) -> tuple[str, str]:
    """The refusal's code and sentence; its details name only what the correction named."""
    assert not isinstance(corrected, ExtractionFacts), "nothing is recorded"
    assert corrected.details == {"resource_kind": "extraction", "extraction": base}
    return corrected.code, corrected.detail


def _facts_of(world: World, project_id: ProjectId) -> tuple[ExtractionFacts, ExtractionFacts]:
    """A first result and its correction, recorded for a project."""
    run = {"project_id": str(project_id), "thread_id": str(ThreadId.generate())}
    first = _first().model_copy(update=run)
    second = _correction(11, first, "Ada", minutes=1).model_copy(update=run)
    world.knowledge.recorded.extend((first, second))
    return first, second


async def test_a_correction_of_an_output_whose_recording_failed_starts_its_lineage(
    world: World,
) -> None:
    base = await store_output(world, world.project_id, "Ada")

    corrected = await _corrected(world, base)

    assert isinstance(corrected, ExtractionFacts)
    assert corrected.instance_data is not None
    assert corrected.instance_data.entity_root == base


async def test_a_correction_of_a_correction_keeps_the_first_results_individuals(
    world: World,
) -> None:
    first, second = _facts_of(world, world.project_id)

    corrected = await _corrected(world, str(second.key))

    assert isinstance(corrected, ExtractionFacts)
    assert corrected.instance_data is not None
    assert corrected.instance_data.entity_root == str(first.key)


@pytest.mark.parametrize(
    "named",
    ["absent", "output elsewhere", "result elsewhere", "revision elsewhere", "revision unrecorded"],
)
async def test_a_base_the_project_does_not_hold_is_refused_as_missing(
    world: World, named: str
) -> None:
    elsewhere = ProjectId.generate()
    base = {
        "absent": f"{ThreadId.generate()}#3",
        "output elsewhere": await store_output(world, elsewhere, "Ada"),
        "result elsewhere": str(_facts_of(world, elsewhere)[1].key),
        "revision elsewhere": f"{await store_output(world, elsewhere, 'Ada')}/r1",
        "revision unrecorded": f"{await store_output(world, world.project_id, 'Ada')}/r1",
    }[named]

    assert _refusal(await _corrected(world, base), base) == (
        ErrorCode.RESOURCE_NOT_FOUND.identifier,
        "No extraction result comes from this Thread entry.",
    )


def _corrected_before(world: World, root: str) -> str:
    """The project's recorded correction of a first result `root`; its key."""
    correction = _correction(11, _first(), "Ada", minutes=1)
    assert correction.instance_data is not None
    recorded = correction.model_copy(
        update={
            "project_id": str(world.project_id),
            "thread_id": str(ThreadId.generate()),
            "instance_data": correction.instance_data.model_copy(update={"entity_root": root}),
        }
    )
    world.knowledge.recorded.append(recorded)
    return str(recorded.key)


@pytest.mark.parametrize("named", ["absent", "result elsewhere"])
async def test_a_root_the_project_does_not_hold_is_refused_as_missing(
    world: World, named: str
) -> None:
    first, _ = _facts_of(world, ProjectId.generate())
    root = str(first.key) if named == "result elsewhere" else f"{ThreadId.generate()}#3"

    code, _ = _refusal(await _corrected(world, _corrected_before(world, root)), root)

    assert code == ErrorCode.RESOURCE_NOT_FOUND.identifier


async def test_a_root_whose_recording_failed_stays_the_root(world: World) -> None:
    root = await store_output(world, world.project_id, "Ada")

    corrected = await _corrected(world, _corrected_before(world, root))

    assert isinstance(corrected, ExtractionFacts)
    assert corrected.instance_data is not None
    assert corrected.instance_data.entity_root == root


async def test_a_failing_store_is_no_missing_base(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = await store_output(world, world.project_id, "Ada")

    async def failing(_source: ResultReference) -> ExtractionRecord:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional store did not answer.")

    monkeypatch.setattr(world.knowledge, "view", failing)
    corrected = await _corrected(world, base)

    assert not isinstance(corrected, ExtractionFacts), "nothing is recorded"
    assert corrected.code == ErrorCode.DEPENDENCY_UNAVAILABLE.identifier
