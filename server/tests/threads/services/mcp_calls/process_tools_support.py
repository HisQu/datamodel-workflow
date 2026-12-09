"""The shared setup of the process MCP tool tests: a fictional data model, a one-step Workflow
whose agent step uses the lookup skill, an accepted turn and the tool context it gives. Fictional
data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.accounts import AccountRole, Principal
from dmw.api.mcp.tool_framework import ToolContext
from dmw.content.public.process import PromptContent, StepContent, StepStart
from dmw.content.public.project import OntologyModuleContent
from dmw.kernel.ids import AgentSessionKey, ThreadId, TurnId
from dmw.kernel.refs import VersionRef
from tests.support import FakeMergeRules, FakePins, at, each
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, lookup_skill, use, workflow
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import FakeConnectorSocket, World

EX: Final = "https://example.invalid/fictional#"
MODEL: Final = f"""@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
ex:Person a owl:Class ; rdfs:label "Person"@en ; skos:altLabel "Human"@en .
ex:Monk a owl:Class ; rdfs:label "Monk"@en ; rdfs:subClassOf ex:Person .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .
ex:livesIn a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Monastery .
"""


def agent_step(prompt: str, skill: str) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Model with the lookup skill",
                "description": "",
                "prompt": prompt,
                "placeholders": {
                    "document": {
                        "source": "selector",
                        "selector": {
                            "kind": "subject_text",
                            "version": 1,
                            "scope": "document",
                            "render": "plain",
                        },
                    }
                },
                "inputs": {},
                "skills": [{"skill": skill, "use": "requested"}],
                "tools": {
                    "dmw": ["read_term_cards"],
                    "item_tools": [],
                    "skill_servers": [],
                },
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


async def started_thread(world: World, start: StepStart) -> tuple[LoadedThread, str]:
    """A Thread on a one-step Workflow whose agent step uses the lookup skill."""
    proposal = Proposal(world)
    await proposal.add(
        OntologyModuleContent(kind="ontology_module", name="Fictional core", turtle=MODEL)
    )
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Model", text="Model this entry: {document}")
    )
    skill = await proposal.add(lookup_skill())
    step = await proposal.add(agent_step(prompt, skill))
    pipeline = await proposal.add(workflow([use("model", step, start=start.value)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Talk about the process",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    return loaded, skill


async def accepted(world: World, socket: FakeConnectorSocket) -> tuple[AgentSessionKey, TurnId]:
    """Accept the first turn the connector was sent and wait until tools may use it."""
    await socket.wait_for("turn.start")
    start = at(socket.of_type("turn.start")[0], "payload")
    note = str(each(start, "input")[-1])
    assert "ontology-lookup" in note, "the turn note names the requested skill"
    assert "Use the skill ontology-lookup" in note
    socket.push("turn.accepted", {"turn_id": at(start, "turn_id"), "attempt": 1})
    turn_id = TurnId.parse(str(at(start, "turn_id")))
    key = AgentSessionKey.parse(str(at(start, "agent_session", "key")))
    thread_id = ThreadId.parse(str(at(start, "thread_id")))
    await wait_until(
        lambda: world.threads.tool_support.active_turn(thread_id, key),
        f"turn {turn_id} to accept tool calls",
        within=2,
    )
    return key, turn_id


async def tool_context(world: World) -> tuple[ToolContext, LoadedThread, str]:
    loaded, skill = await started_thread(world, StepStart.AUTOMATIC)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        key, _turn_id = await accepted(world, socket)
        active = await world.threads.tool_support.active_turn(loaded.thread.thread_id, key)
    reloaded = await world.threads.runner.load(loaded.thread.thread_id)
    context = ToolContext(
        content=world.content,
        threads=world.threads,
        loaded=reloaded,
        active=active,
        principal=Principal(user_id=world.host, account_role=AccountRole.MEMBER),
        pins=FakePins(),
        merge_rules=FakeMergeRules(),
        settings=world.threads.settings.mcp_endpoint,
    )
    return context, loaded, skill
