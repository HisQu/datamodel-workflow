"""Spec (workflows.md R10; accounts.md ST-1): which batches need their pins first is the
project's rule `large_batch_pilot_above`, off by default (frictionless: a member acts alone,
and a limit is an opt-in setting). Where it is on, a plan with more documents than its number
runs only at a released content version and after a pilot. MongoDB, a fake connector,
fictional entries and people only."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import LARGE_BATCH_PILOT_ABOVE_WHEN_ON
from dmw.kernel.errors import ErrorCode
from dmw.threads.domain.lifecycles import StepProgressState
from tests.threads.batches.test_plan_unit_steps import (
    _confirm,
    _corpus,
    _extraction,
    _finished,
    _path,
    _request,
    _start,
)
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.kernel.ids import ProjectId, ThreadId
    from dmw.kernel.refs import CollectionVersionRef
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@dataclass(frozen=True, slots=True)
class _LargeBatchRule:
    """A project's rule `large_batch_pilot_above` as module A would answer it."""

    above: int | None

    async def pilot_above(self, project_id: ProjectId) -> int | None:
        del project_id
        return self.above


async def _documents(
    world: World, rule: _LargeBatchRule, count: int
) -> Callable[[], Awaitable[ThreadId]]:
    """`count` documents under `rule`; the returned call starts a Run, confirms its plan and
    requests its `run_units` step, once a connector is connected."""
    world.threads.batches.large_batches.attach(rule)
    await _corpus(world, *[(f"short-{n}", f"Invented {n}.\n1. A petition.") for n in range(count)])
    pipeline, version = await _extraction(world)
    return partial(_plan_and_run, world, pipeline, version)


async def _plan_and_run(world: World, pipeline: str, version: CollectionVersionRef) -> ThreadId:
    thread = await _start(world, pipeline, version)
    await _confirm(world, thread, "review_plan", ("plan", "plan"))
    await _request(world, thread, "run_units")
    return thread


async def test_a_large_batch_needs_a_released_content_version_and_a_pilot_where_the_rule_is_on(
    processes_world: World,
) -> None:
    """R10, where the project switched the rule on: more documents than its number and no
    pilot of this unit Workflow at this content version: the step fails before any unit
    runs."""
    world = processes_world
    run = await _documents(world, _LargeBatchRule(above=2), 3)
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread = await run()

        async def failed() -> bool | None:
            loaded = await world.threads.runner.load(thread)
            state = loaded.view.step_progress["run_units"].state
            return True if state is StepProgressState.FAILED else None

        await wait_until(failed, "run_units to fail")
        assert not socket.of_type("turn.start"), "no unit ran"
    problem = _finished(await _path(world, thread), "run_units").problem
    assert problem is not None
    assert problem.code == ErrorCode.ILLEGAL_STATE_TRANSITION.identifier
    assert not await world.threads.batches.storage.batches.list_of_project(
        world.project_id, started_by=None, limit=10
    ), "no batch exists"


async def test_a_large_batch_starts_without_a_pilot_while_the_rule_is_off(
    processes_world: World,
) -> None:
    """The rule is off by default (frictionless; the owner's standing product word): a
    member's batch of any size starts at once, with no pilot: also one larger than the number
    the rule would take if switched on."""
    world = processes_world
    run = await _documents(world, _LargeBatchRule(above=None), LARGE_BATCH_PILOT_ABOVE_WHEN_ON + 1)
    async with connected(world, features=[TOOL_RUNS]):
        await run()

        async def started() -> bool | None:
            return (
                True
                if await world.threads.batches.storage.batches.list_of_project(
                    world.project_id, started_by=None, limit=10
                )
                else None
            )

        await wait_until(started, "the batch to start")
