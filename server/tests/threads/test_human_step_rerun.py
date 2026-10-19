"""Running a human step again (threads.md T-7, `done -> in_progress: rerun`; FR-WF-4): an
explicit step request for a human step asks the participants again, as a new
`human_step_requested` entry, and never builds an agent turn. While a human step waits, a
second one is refused. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content import HumanStepDefinition, StepContent, TextResponse
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef
from dmw.threads.connector_hub.protocol.turns import TurnKind
from dmw.threads.domain.entries import HumanStepRequestedPayload, UserAuthor
from dmw.threads.domain.lifecycles import StepProgressState
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

DESCRIBE_STEP: Final = StepContent(
    kind="step",
    definition=HumanStepDefinition(
        kind="human",
        name="Describe the change",
        description="A participant says what the fictional process should do.",
        instructions="Describe what Valdoria's register should mark.",
        inputs={},
        response=TextResponse(kind="text"),
    ),
)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _start_on_human_steps(world: World, keys: list[str]) -> LoadedThread:
    proposal = Proposal(world)
    step = await proposal.add(DESCRIBE_STEP)
    pipeline = await proposal.add(workflow([use(key, step) for key in keys]))
    version = await proposal.merge()
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Describe a fictional change",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


async def _answer(world: World, loaded: LoadedThread, comment: str, key: str) -> None:
    view = (await world.threads.runner.load(loaded.thread.thread_id)).view
    assert view.open_human_step is not None
    await world.threads.conversation.record_human_input(
        loaded.thread.thread_id,
        answers_entry=view.open_human_step.request_entry,
        comment=comment,
        choice=None,
        result=None,
        client_key=key,
        actor=world.host,
    )


async def _run_step(world: World, loaded: LoadedThread, step_key: str, key: str) -> None:
    await world.threads.conversation.request_turn(
        loaded.thread.thread_id,
        turn_kind=TurnKind.STEP,
        step_key=step_key,
        step=None,
        input_entries={},
        client_key=key,
        actor=world.host,
    )


async def test_running_a_done_human_step_again_asks_the_participants_again(world: World) -> None:
    loaded = await _start_on_human_steps(world, ["describe"])
    thread_id = loaded.thread.thread_id
    await _answer(world, loaded, "Mark the offices.", "first-answer")
    assert (await world.threads.runner.load(thread_id)).view.step_progress[
        "describe"
    ].state is StepProgressState.DONE

    await _run_step(world, loaded, "describe", "rerun")
    await _run_step(world, loaded, "describe", "rerun")  # a retry returns the same entry

    view = (await world.threads.runner.load(thread_id)).view
    assert view.step_progress["describe"].state is StepProgressState.IN_PROGRESS
    assert view.open_turn is None
    entries = await world.threads.reads.entries(thread_id, after=0, limit=50)
    requests = [entry for entry in entries if isinstance(entry.payload, HumanStepRequestedPayload)]
    assert len(requests) == 2
    assert isinstance(requests[-1].author, UserAuthor), "the rerun names who asked for it"

    await _answer(world, loaded, "Mark the offices and the dioceses.", "second-answer")
    assert (await world.threads.runner.load(thread_id)).view.step_progress[
        "describe"
    ].state is StepProgressState.DONE


async def test_a_human_step_is_not_requested_while_another_one_waits(world: World) -> None:
    loaded = await _start_on_human_steps(world, ["describe", "confirm"])
    await _answer(world, loaded, "Mark the offices.", "first-answer")
    view = (await world.threads.runner.load(loaded.thread.thread_id)).view
    assert view.open_human_step is not None
    assert view.open_human_step.step_key == "confirm"

    with pytest.raises(DmwError) as raised:
        await _run_step(world, loaded, "describe", "rerun-while-waiting")

    assert raised.value.code is ErrorCode.THREAD_BUSY
