"""Spec: F106 with the 25 Nov live failure. A reasoning level the host chooses for a Run is
refused when they choose it, naming the levels the host's PC reports, not at the turn; a level
whose offer the report cannot tell is left to the PC. Fictional people, devices and LLMs."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads import AgentRoute, CapabilityReport
from tests.threads.fictional_threads import AGENT_ID, capability_report
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _report(*efforts: str) -> CapabilityReport:
    report = capability_report()
    agents = report["agents"]
    assert isinstance(agents, list)
    agent = agents[0]
    assert isinstance(agent, dict)
    agent["default_model_id"] = "fake-model-a"
    agent["reasoning_efforts"] = [
        {"effort_id": effort, "display_name": effort.title()} for effort in efforts
    ]
    return CapabilityReport.model_validate(report)


async def _choose(world: World, loaded: LoadedThread, route: AgentRoute) -> None:
    view = (await world.threads.runner.load(loaded.thread.thread_id)).view
    await world.threads.hosting.change_settings(
        loaded.thread.thread_id,
        expected_last_entry=view.last_number,
        settings=view.settings.model_copy(update={"route": route}),
        bindings=view.bindings,
        actor=world.host,
    )


async def test_a_chosen_level_the_pc_does_not_report_is_refused_with_the_offered_ones(
    world: World,
) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional Run that chooses its level",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="efforts",
    )
    standard = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None)
    async with connected(world):
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.storage.reports.store(
            world.connector_id, world.host, _report("medium", "high"), world.clock.now()
        )
        with pytest.raises(DmwError) as refused:
            await _choose(world, loaded, standard.model_copy(update={"reasoning_effort": "xhigh"}))
        await _choose(world, loaded, standard.model_copy(update={"reasoning_effort": "high"}))
        other_llm = AgentRoute(
            kind="agent", agent_id=AGENT_ID, model_id="fake-model-b", reasoning_effort="xhigh"
        )
        await _choose(world, loaded, other_llm)

    assert refused.value.code is ErrorCode.MODEL_UNAVAILABLE
    assert refused.value.details["offered_efforts"] == ["medium", "high"]
    view = (await world.threads.runner.load(loaded.thread.thread_id)).view
    assert view.settings.route == other_llm, "an LLM whose levels are unknown is the PC's to judge"
