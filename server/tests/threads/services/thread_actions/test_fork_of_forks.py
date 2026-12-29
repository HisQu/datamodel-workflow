"""Spec: threads.md, As built: fork continuation and reruns, RF-01 (Sol review, 26 Oct). A
fork of a fork can move to another Workflow version again, and again: W0, then W1 with a
changed step, then W2 with a removed, a renamed and a nested step, then W3 with a changed
nested step. Each fork finishes its suffix and completes, and every path loads after a
restart. Through the real fork service over a disposable MongoDB; fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import ForkOriginPayload, RetainedStep
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.protocol.turns import TurnKind
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.services.thread_actions.test_fork_onto_new_versions import (
    _answer,
    _completed,
    _human_step,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

DONE: Final = StepProgressState.DONE
DUE: Final = StepProgressState.DUE
NOT_DUE: Final = StepProgressState.NOT_DUE


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _nested(key: str, inner: str) -> JsonValue:
    return {"key": key, "workflow": inner, "role": "main"}


async def _fork(
    world: World,
    parent: LoadedThread,
    pipeline: str,
    version: CollectionVersionRef,
    key: str,
) -> LoadedThread:
    return await world.threads.starts.fork(
        parent.thread.thread_id,
        project_id=world.project_id,
        at_entry=parent.view.last_number,
        title=f"Fork {key}",
        bindings=parent.view.bindings.model_copy(update={"content_version": str(version)}),
        workflow=VersionRef.parse(pipeline),
        continue_with_step=None,
        actor=world.host,
        client_key=key,
    )


async def _run(world: World, thread: LoadedThread, step_key: str) -> None:
    """The host runs the step the fork continues with, and answers it."""
    await world.threads.conversation.request_turn(
        thread.thread.thread_id,
        turn_kind=TurnKind.STEP,
        step_key=step_key,
        step=None,
        input_entries={},
        client_key=f"run-{step_key}",
        actor=world.host,
    )
    await _answer(world, thread, f"answer-{step_key}")


def _states(thread: LoadedThread) -> dict[str, StepProgressState]:
    return {key: progress.state for key, progress in thread.view.step_progress.items()}


def _retained(thread: LoadedThread) -> tuple[RetainedStep, ...] | None:
    origin = thread.path[thread.thread.first_own_number - 1].payload
    assert isinstance(origin, ForkOriginPayload)
    return origin.retained_steps


async def test_a_fork_of_a_fork_moves_to_another_workflow_version_again(world: World) -> None:
    parent, pipeline, describe, confirm = await _completed(world)
    pipeline_id = VersionRef.parse(pipeline).item_id

    # W1: `confirm` reworded.
    proposal = Proposal(world)
    confirm_again = await proposal.replace(
        VersionRef.parse(confirm).item_id, _human_step("Confirm the description again")
    )
    first = await proposal.replace(
        pipeline_id, workflow([use("describe", describe), use("confirm", confirm_again)])
    )
    first_fork = await _fork(world, parent, first, await proposal.merge(), "w1")
    assert _states(first_fork) == {"describe": DONE, "confirm": DUE}
    await _run(world, first_fork, "confirm")
    first_fork = await world.threads.runner.load(first_fork.thread.thread_id)
    assert first_fork.view.workflow_completed

    # W2: `confirm` removed, its step renamed `check`, and a nested Workflow `group`.
    proposal = Proposal(world)
    ask = await proposal.add(_human_step("Ask about the fictional register"))
    inner = await proposal.add(workflow([use("ask", ask)]))
    second = await proposal.replace(
        pipeline_id,
        workflow([use("describe", describe), use("check", confirm_again), _nested("group", inner)]),
    )
    second_fork = await _fork(world, first_fork, second, await proposal.merge(), "w2")
    assert _retained(second_fork) == (RetainedStep(step_key="describe", state=DONE),)
    assert _states(second_fork) == {"describe": DONE, "check": DUE, "group.ask": NOT_DUE}
    await _run(world, second_fork, "check")
    await _answer(world, second_fork, "answer-ask")  # asked by itself once `check` is done
    second_fork = await world.threads.runner.load(second_fork.thread.thread_id)
    assert set(_states(second_fork).values()) == {DONE}
    assert second_fork.view.workflow_completed

    # W3: the nested step changed; everything before it is kept.
    proposal = Proposal(world)
    ask_again = await proposal.replace(
        VersionRef.parse(ask).item_id, _human_step("Ask about the register again")
    )
    inner_again = await proposal.replace(
        VersionRef.parse(inner).item_id, workflow([use("ask", ask_again)])
    )
    third = await proposal.replace(
        pipeline_id,
        workflow(
            [use("describe", describe), use("check", confirm_again), _nested("group", inner_again)]
        ),
    )
    third_fork = await _fork(world, second_fork, third, await proposal.merge(), "w3")
    assert _states(third_fork) == {"describe": DONE, "check": DONE, "group.ask": DUE}
    await _run(world, third_fork, "group.ask")

    restarted = world.restarted()
    for thread in (parent, first_fork, second_fork, third_fork):
        loaded = await restarted.runner.load(thread.thread.thread_id)
        assert loaded.view.workflow_completed, "every fork completes and loads after a restart"
