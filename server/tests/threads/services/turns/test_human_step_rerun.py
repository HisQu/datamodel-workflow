"""Running a human step again (threads.md T-7, `done -> in_progress: rerun`; FR-WF-4): an
explicit step request for a human step asks the participants again, as a new
`human_step_requested` entry, and never builds an agent turn. While a human step waits, a
second one is refused. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import HumanStepDefinition, StepContent, TextResponse
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import HumanStepRequestedPayload, UserAuthor
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.protocol.turns import TurnKind
from dmw.threads.services.turns.runner import Runner
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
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
    after = (await world.threads.runner.load(loaded.thread.thread_id)).view
    assert after.open_human_step == view.open_human_step, "a human rerun supersedes nothing"


async def test_concurrent_answers_commit_only_one_valid_answer(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    loaded = await _start_on_human_steps(world, ["describe"])
    waiting = (await world.threads.runner.load(loaded.thread.thread_id)).view.open_human_step
    assert waiting is not None
    original = Runner.load
    barrier = asyncio.Barrier(2)
    reads = 0

    async def load(self: Runner, thread_id: ThreadId) -> LoadedThread:
        nonlocal reads
        snapshot = await original(self, thread_id)
        reads += 1
        if reads <= 2:
            await barrier.wait()
        return snapshot

    monkeypatch.setattr(Runner, "load", load)
    outcomes = await asyncio.gather(
        *(
            world.threads.conversation.record_human_input(
                loaded.thread.thread_id,
                answers_entry=waiting.request_entry,
                comment=f"Fictional answer {index}",
                choice=None,
                result=None,
                client_key=f"answer-{index}",
                actor=world.host,
            )
            for index in range(2)
        ),
        return_exceptions=True,
    )
    errors = [outcome for outcome in outcomes if isinstance(outcome, DmwError)]
    assert len(errors) == 1
    assert errors[0].code is ErrorCode.THREAD_LOG_CONFLICT
    final = await original(world.threads.runner, loaded.thread.thread_id)
    assert final.view.open_human_step is None
    assert final.view.step_progress["describe"].state is StepProgressState.DONE
    assert sum(entry.kind.value == "human_input" for entry in final.path) == 1


async def test_fork_at_waiting_human_step_keeps_an_answerable_request(world: World) -> None:
    source = await _start_on_human_steps(world, ["describe", "confirm"])
    waiting = source.view.open_human_step
    assert waiting is not None
    fork = await world.threads.starts.fork(
        source.thread.thread_id,
        at_entry=waiting.request_entry,
        title="Fictional fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="fork-human",
    )
    assert fork.view.open_human_step == waiting
    with pytest.raises(DmwError) as error:
        await _run_step(world, fork, "describe", "request-again")
    assert error.value.code is ErrorCode.THREAD_BUSY
    await _answer(world, fork, "The fork's answer.", "fork-answer")
    resumed = await world.threads.runner.load(fork.thread.thread_id)
    assert resumed.view.step_progress["describe"].state is StepProgressState.DONE
    assert resumed.view.open_human_step is not None
    assert resumed.view.open_human_step.step_key == "confirm"
    parent = await world.threads.runner.load(source.thread.thread_id)
    assert parent.view.open_human_step == waiting
    await _answer(world, source, "The parent's answer.", "parent-answer")
    assert sum(entry.kind.value == "human_input" for entry in resumed.path) == 1
