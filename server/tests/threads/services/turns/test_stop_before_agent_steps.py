"""Spec: O4 of proposal section 0.8 (built provisionally, awaiting Johannes's answer). His words
(2 Nov, 18:19): review the filled inputs "beofre the step goes", and run "one step at the time
like in a jupyter notebook" (28 Oct). While a Run's "Stop before agent steps" is on, an agent
step that would start by itself waits until the person runs it; Run still runs it. A Run of a
Workflow not yet proven (`proven: false`, WI-2.7) starts with it on; one whose Workflow says
nothing starts as today (5A); a start that says otherwise wins. Through the real path over a
disposable MongoDB with a fake connector; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.threads import LoadedThread, ThreadSettings
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_run_that_stops_before_agent_steps_runs_one_only_when_asked(world: World) -> None:
    settings = world.settings().model_copy(update={"stop_before_agent_steps": True})
    loaded = await _start(world, proven=None, settings=settings)
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.runner.advance(thread_id)
        assert socket.of_type("turn.start") == [], "the agent step waits to be run"
        assert _requests(await world.threads.runner.load(thread_id)) == []

        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="annotate",
            step=None,
            input_entries={},
            input_values={},
            client_key="run-annotate",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
    assert len(_requests(await world.threads.runner.load(thread_id))) == 1


@pytest.mark.parametrize(
    ("proven", "stops"),
    [
        pytest.param(False, True, id="not-yet-proven"),
        pytest.param(True, False, id="proven"),
        pytest.param(None, False, id="nobody-said"),
    ],
)
async def test_a_runs_stop_follows_whether_its_workflow_is_proven(
    world: World, *, proven: bool | None, stops: bool
) -> None:
    loaded = await _start(world, proven=proven, settings=world.settings())
    assert loaded.view.settings.stop_before_agent_steps is stops


async def test_a_start_that_says_otherwise_wins_and_a_batch_item_never_stops(
    world: World,
) -> None:
    said = world.settings().model_copy(update={"stop_before_agent_steps": False})
    started = await _start(world, proven=False, settings=said)
    assert started.view.settings.stop_before_agent_steps is False

    asked = world.settings().model_copy(update={"stop_before_agent_steps": True})
    item = await _start(world, proven=False, settings=asked, continuing_job=True)
    assert item.view.settings.stop_before_agent_steps is False, "a batch item runs on its own"


async def _start(
    world: World,
    *,
    proven: bool | None,
    settings: ThreadSettings,
    continuing_job: bool = False,
) -> LoadedThread:
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = (await proposal.add(LABELS)).split("@")[0]
    step = await proposal.add(annotation_step(prompt, labels, required=False))
    content = workflow([use("annotate", step, start="automatic")])
    if proven is not None:
        content = content.model_copy(update={"proven": proven})
    pipeline = await proposal.add(content)
    version = await proposal.merge()
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate a fictional entry step by step",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=settings,
        actor=world.host,
        client_key=f"start-{proven}-{continuing_job}",
        continuing_job=continuing_job,
    )


def _requests(loaded: LoadedThread) -> list[TurnRequestedPayload]:
    return [
        entry.payload for entry in loaded.path if isinstance(entry.payload, TurnRequestedPayload)
    ]
