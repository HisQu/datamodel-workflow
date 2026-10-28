"""The LLM a start chooses runs the first agent step (F106, TR-A2-04): a start's routes are
written with the Thread's first entry, and the first agent turn the runner dispatches once the
Thread goes live carries the chosen route and reasoning effort, the step's own route over the
Thread's default. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import PromptContent, StepContent
from dmw.kernel.refs import VersionRef
from dmw.threads import AgentRoute, StartRoutes
from tests.support import at
from tests.threads.fictional_threads import AGENT_ID
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

DEFAULT = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None, reasoning_effort="high")
OWN = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id="fake-model-a", reasoning_effort="low")


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _agent_step(prompt: str) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Describe the register",
                "description": "Describes a fictional register.",
                "prompt": prompt,
                "placeholders": {},
                "inputs": {},
                "skills": [],
                "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
                "output": {"kind": "text"},
                "session": {"mode": "isolated"},
                "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                "requirements": [{"capability": "text", "equals": True}],
                "limits": None,
            },
        }
    )


async def test_the_first_agent_step_runs_on_the_llm_and_effort_its_start_chose(
    world: World,
) -> None:
    proposal = Proposal(world)
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Describe", text="Describe Valdoria's register.")
    )
    step = await proposal.add(_agent_step(prompt))
    pipeline = await proposal.add(workflow([use("describe", step)]))
    version = await proposal.merge()

    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Describe a fictional register",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start-with-routes",
        routes=StartRoutes(route=DEFAULT, step_routes={"describe": OWN}),
    )
    settings = loaded.view.settings
    assert (settings.route, settings.step_routes) == (DEFAULT, {"describe": OWN})

    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")

    assert at(start, "step_key") == "describe"
    assert at(start, "route") == OWN.model_dump(mode="json")
