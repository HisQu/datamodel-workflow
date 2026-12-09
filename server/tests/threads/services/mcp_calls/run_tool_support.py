"""Shared by the `run_tool` tests: a Thread whose agent step may run a fictional tool, and
what its fake connector is sent and answers. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts import AccountRole, Principal
from dmw.api.mcp.tool_framework import ToolContext
from dmw.content.public.process import PromptContent, StepContent
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnState
from tests.support import FakeMergeRules, FakePins, at
from tests.threads.process_support import Proposal, expand_tool, guideline_tool, use, workflow
from tests.threads.tool_run_support import run_finished
from tests.threads.waiting import turn_in_state

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.kernel.ids import AgentSessionKey, TurnId
    from dmw.threads import LoadedThread, ThreadEntry
    from dmw.threads.domain.settings import ThreadSettings
    from tests.threads.support import FakeConnectorSocket, World


def units(world: World, text: str) -> JsonValue:
    return [
        {
            "unit": str(world.document),
            "text": text,
            "text_sha256": "sha256:" + "1" * 64,
            "source_map": [],
        }
    ]


def _agent_step(prompt: str, tool: str) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Expand with the tool",
                "description": "",
                "prompt": prompt,
                "placeholders": {},
                "inputs": {},
                "skills": [],
                "tools": {"dmw": [], "item_tools": [tool], "skill_servers": []},
                "output": {"kind": "text"},
                "session": {"mode": "isolated"},
                "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                "requirements": [
                    {"capability": "text", "equals": True},
                    {"capability": "tools", "equals": True},
                ],
                "limits": None,
            },
        }
    )


async def tool_thread(
    world: World, *, start: str, settings: ThreadSettings | None = None
) -> tuple[LoadedThread, str, str]:
    """A Thread on a one-step Workflow whose agent step may run the expand tool, which is
    merged; and a second merged tool the step does not give."""
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    other = await proposal.add(guideline_tool())
    prompt = await proposal.add(PromptContent(kind="prompt", name="Expand", text="Expand it."))
    step = await proposal.add(_agent_step(prompt, tool))
    pipeline = await proposal.add(workflow([use("expand", step, start=start)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Expand with a tool",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=settings or world.settings(),
        actor=world.host,
        client_key="start",
    )
    return loaded, tool, other


async def reached(world: World, start: object, state: str = "running") -> TurnId:
    record = await turn_in_state(world, str(at(start, "turn_id")), TurnState(state))
    return record.turn_id


async def tool_context(world: World, loaded: LoadedThread, key: AgentSessionKey) -> ToolContext:
    thread_id = loaded.thread.thread_id
    return ToolContext(
        content=world.content,
        threads=world.threads,
        loaded=await world.threads.runner.load(thread_id),
        active=await world.threads.tool_support.active_turn(thread_id, key),
        principal=Principal(user_id=world.host, account_role=AccountRole.MEMBER),
        pins=FakePins(),
        merge_rules=FakeMergeRules(),
        settings=world.threads.settings.mcp_endpoint,
    )


async def nth_turn_start(socket: FakeConnectorSocket, count: int) -> object:
    """The `count`-th `turn.start` the connector was sent, once it arrives."""
    await socket.wait_for("turn.start", count)
    return at(socket.of_type("turn.start")[count - 1], "payload")


def push_finished_run(
    socket: FakeConnectorSocket, start: object, outputs: Mapping[str, JsonValue]
) -> None:
    """The connector accepts the run and reports it finished with `outputs`, each output's
    value by its name, without waiting for the server's ack (`tool_run_support.run_finished`)."""
    finished = run_finished(start, outputs)
    socket.push("turn.accepted", {"turn_id": finished["turn_id"], "attempt": finished["attempt"]})
    socket.push("turn.finished", finished)


async def thread_entries(world: World, loaded: LoadedThread) -> list[ThreadEntry]:
    return list(await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200))
