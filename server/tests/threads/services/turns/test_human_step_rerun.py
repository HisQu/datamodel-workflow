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
from dmw.kernel.events import EventBus
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import (
    HumanInputPayload,
    HumanStepRequestedPayload,
    UserAuthor,
    user_author,
)
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.protocol.turns import TurnKind
from dmw.threads.services.thread_actions.conversation import HUMAN_INPUT_KEY_PREFIX
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog
from dmw.threads.services.turns.runner import Runner
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from collections.abc import Coroutine

    from dmw.kernel.ids import ThreadId
    from dmw.threads import LoadedThread
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

LOCK_WAIT: Final = 10.0
"""Seconds a test waits for work that takes the Thread's lock, so a deadlock fails fast."""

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
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Describe a fictional change",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    await world.threads.wakes.settled()  # the first step is requested once the runner is woken
    return loaded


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
    await world.threads.wakes.settled()  # what the answer made due is requested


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
    await world.threads.wakes.settled()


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


def _answer_request(
    world: World, thread_id: ThreadId, request_entry: int, index: int
) -> Coroutine[object, object, ThreadEntry]:
    return world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=request_entry,
        comment=f"Fictional answer {index}",
        choice=None,
        result=None,
        client_key=f"answer-{index}",
        actor=world.host,
    )


async def test_concurrent_answers_commit_only_one_valid_answer(world: World) -> None:
    """One request takes one answer (W-11). In one server process answers take the Thread's
    lock in turn (E2, Sol round 2), so the second finds the request answered."""
    loaded = await _start_on_human_steps(world, ["describe"])
    thread_id = loaded.thread.thread_id
    waiting = (await world.threads.runner.load(thread_id)).view.open_human_step
    assert waiting is not None

    outcomes = await asyncio.wait_for(
        asyncio.gather(
            *(_answer_request(world, thread_id, waiting.request_entry, i) for i in range(2)),
            return_exceptions=True,
        ),
        LOCK_WAIT,
    )

    errors = [outcome for outcome in outcomes if isinstance(outcome, DmwError)]
    assert len(errors) == 1
    assert errors[0].code is ErrorCode.ILLEGAL_STATE_TRANSITION
    final = await world.threads.runner.load(thread_id)
    assert final.view.open_human_step is None
    assert final.view.step_progress["describe"].state is StepProgressState.DONE
    assert sum(entry.kind.value == "human_input" for entry in final.path) == 1


async def test_another_processs_answer_meanwhile_makes_this_answer_conflict(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One request takes one answer (W-11) across server processes too: the Thread's lock
    holds in one process, and another one's answer landing after this one read the Run makes
    this one's append, conditional on what it read, conflict."""
    loaded = await _start_on_human_steps(world, ["describe"])
    thread_id = loaded.thread.thread_id
    waiting = (await world.threads.runner.load(thread_id)).view.open_human_step
    assert waiting is not None
    original = Runner.load
    other_process = ThreadLog(
        world.threads.storage, events=EventBus(), now=world.clock.now, retry_limit=10
    )
    answered: list[int] = []

    async def load(self: Runner, loaded_id: ThreadId) -> LoadedThread:
        snapshot = await original(self, loaded_id)
        if loaded_id == thread_id and not answered:
            appended = await other_process.append(
                snapshot.thread,
                EntryDraft(
                    author=user_author(world.host),
                    payload=HumanInputPayload(
                        kind="human_input",
                        answers_entry=waiting.request_entry,
                        comment="Answered in another process",
                        choice=None,
                        result=None,
                    ),
                    idempotency_key=f"{HUMAN_INPUT_KEY_PREFIX}other-process",
                ),
                expected_last=snapshot.view.last_number,
            )
            answered.append(appended.entry.number)
        return snapshot

    monkeypatch.setattr(Runner, "load", load)
    with pytest.raises(DmwError) as conflicted:
        await asyncio.wait_for(
            _answer_request(world, thread_id, waiting.request_entry, 0), LOCK_WAIT
        )
    monkeypatch.undo()

    assert conflicted.value.code is ErrorCode.THREAD_LOG_CONFLICT
    final = await world.threads.runner.load(thread_id)
    assert final.view.step_progress["describe"].state is StepProgressState.DONE
    assert [entry.number for entry in final.path if entry.kind.value == "human_input"] == answered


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
