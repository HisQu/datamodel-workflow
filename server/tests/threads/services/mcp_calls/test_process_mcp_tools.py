"""The MCP tools of processes as data (processes.md P-10 to P-12; build plan WP6a, WP6b):
an agent turn lists and reads exactly its step's skills, a skill it was not given is
`tool_not_allowed`, term cards and term usage read the bound model version and record
what they read, and process items are listed, read and validated without committing.
Fictional data only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF

from dmw.accounts import AccountRole, Principal
from dmw.api.mcp.tool_framework import ToolContext
from dmw.api.mcp.tools import process_discovery
from dmw.api.mcp.tools.data_types import ReadDataType, ReadDataTypeInput
from dmw.api.mcp.tools.process_discovery import (
    FindProcessItems,
    FindProcessItemsInput,
    ItemUsages,
    ItemUsagesInput,
    ReadProcessGraph,
    ReadProcessGraphInput,
)
from dmw.api.mcp.tools.process_items import (
    ListProcessItems,
    ListProcessItemsInput,
    ListSkills,
    ListSkillsInput,
    ReadProcessItem,
    ReadProcessItemInput,
    ReadSkill,
    ReadSkillInput,
    ValidateDefinition,
    ValidateDefinitionInput,
)
from dmw.api.mcp.tools.term_reads import (
    FindTermUsage,
    ReadTermCards,
    TermCardsInput,
    TermUsageInput,
)
from dmw.content.public.process import (
    ArtifactContent,
    ArtifactMediaType,
    ModuleKind,
    PromptContent,
    StepContent,
    StepStart,
)
from dmw.content.public.project import (
    CreateItem,
    FewShotExampleContent,
    OntologyModuleContent,
    ProjectItemKind,
    ShapesContent,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ItemId, ProjectId, ThreadId, TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from tests.content.fictional_definitions import REVIEW_STEP, new_reference
from tests.content.process.test_project_libraries import (
    bindings_artifact,
    fictional_library,
    merged,
)
from tests.support import FakePins, at, each
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, lookup_skill, use, workflow
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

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


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _agent_step(prompt: str, skill: str) -> StepContent:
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


async def _started_thread(world: World, start: StepStart) -> tuple[LoadedThread, str]:
    """A Thread on a one-step Workflow whose agent step uses the lookup skill."""
    proposal = Proposal(world)
    await proposal.add(
        OntologyModuleContent(kind="ontology_module", name="Fictional core", turtle=MODEL)
    )
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Model", text="Model this entry: {document}")
    )
    skill = await proposal.add(lookup_skill())
    step = await proposal.add(_agent_step(prompt, skill))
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


async def _accepted(world: World, socket: FakeConnectorSocket) -> tuple[AgentSessionKey, TurnId]:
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


async def _context(world: World) -> tuple[ToolContext, LoadedThread, str]:
    loaded, skill = await _started_thread(world, StepStart.AUTOMATIC)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        key, _turn_id = await _accepted(world, socket)
        active = await world.threads.tool_support.active_turn(loaded.thread.thread_id, key)
    reloaded = await world.threads.runner.load(loaded.thread.thread_id)
    context = ToolContext(
        content=world.content,
        threads=world.threads,
        loaded=reloaded,
        active=active,
        principal=Principal(user_id=world.host, account_role=AccountRole.MEMBER),
        pins=FakePins(),
        settings=world.threads.settings.mcp_endpoint,
    )
    return context, loaded, skill


async def test_an_agent_turn_lists_and_reads_its_skills_and_no_other(world: World) -> None:
    context, _loaded, skill = await _context(world)

    assert context.active.request.tools.dmw == [
        "read_term_cards",
        "list_skills",
        "read_skill",
        "read_skill_file",
        "save_memory",
    ], "P-10 adds skill reads; D-4 adds saving by the host's KEEP preference"
    await world.threads.tool_support.check_tool(context.active, "read_skill", "fictional-token")

    listed = await ListSkills().run(context, ListSkillsInput())
    assert listed.output.model_dump()["skills"] == [
        {
            "name": "ontology-lookup",
            "description": "Find ontology terms step by step.",
            "use": "requested",
            "skill": skill,
        }
    ]
    read = await ReadSkill().run(context, ReadSkillInput(name="ontology-lookup"))
    skill_md = read.output.model_dump()["skill_md"]
    assert skill_md.startswith("---\nname: ontology-lookup\n")
    assert "Search terms, then read their cards." in skill_md
    assert skill in read.references_read

    with pytest.raises(DmwError) as refused:
        await ReadSkill().run(context, ReadSkillInput(name="guideline-lookup"))
    assert refused.value.code is ErrorCode.TOOL_NOT_ALLOWED


async def test_a_token_may_make_its_calls_per_minute_and_no_more(world: World) -> None:
    """`calls_per_minute_per_token` (mcp-endpoint.md): counted per token, in a window of
    one minute; another token, or the same one a minute later, is admitted."""
    context, _loaded, _skill = await _context(world)
    tools = world.threads.tool_support
    for _call in range(world.threads.settings.mcp_endpoint.calls_per_minute_per_token):
        await tools.check_tool(context.active, "read_skill", "fictional-token-a")

    with pytest.raises(DmwError) as refused:
        await tools.check_tool(context.active, "read_skill", "fictional-token-a")
    assert refused.value.code is ErrorCode.RATE_LIMITED
    await tools.check_tool(context.active, "read_skill", "fictional-token-b")
    world.clock.advance(timedelta(minutes=1))
    await tools.check_tool(context.active, "read_skill", "fictional-token-a")


async def test_a_step_a_participant_starts_may_call_its_tools(world: World) -> None:
    loaded, _skill = await _started_thread(world, StepStart.ON_REQUEST)
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)

        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="model",
            step=None,
            input_entries={},
            client_key="run-model",
            actor=world.host,
        )
        key, turn_id = await _accepted(world, socket)

        active = await world.threads.tool_support.active_turn(thread_id, key)
    assert active.turn.turn_id == turn_id, "the MCP endpoint finds the requested turn running"


async def test_term_cards_and_usage_read_the_bound_version_and_record_it(world: World) -> None:
    context, _loaded, _skill = await _context(world)
    version = context.loaded.view.bindings.content_version

    cards = await ReadTermCards().run(
        context,
        TermCardsInput(
            iris=[f"{EX}Person", f"{EX}Unicorn"],
            annotation_properties=["http://www.w3.org/2004/02/skos/core#altLabel"],
        ),
    )
    output = cards.output.model_dump()
    assert output["unknown_iris"] == [f"{EX}Unicorn"]
    (card,) = output["cards"]
    assert card["iri"] == f"{EX}Person"
    assert card["annotations"] == {
        "http://www.w3.org/2004/02/skos/core#altLabel": [{"text": "Human", "language": "en"}]
    }
    assert cards.references_read[0] == version
    # Spec: PK-1 follow-up: every module read has an explicit bare blob version.
    (module,) = output["modules"]
    assert module == {
        "reference": cards.references_read[1],
        "version": str(VersionRef.parse(cards.references_read[1]).version),
    }
    assert card["module"] == module

    data_type = await ReadDataType().run(context, ReadDataTypeInput(iri=f"{EX}Person"))
    assert data_type.output.model_dump()["ontology_modules"] == [module]
    assert data_type.output.model_dump()["defined_in"] == module

    usage = await FindTermUsage().run(context, TermUsageInput(iri=f"{EX}Person"))
    found = usage.output.model_dump()
    assert found["domain_of"] == [f"{EX}livesIn"]
    assert found["subclasses"] == [f"{EX}Monk"]
    assert usage.references_read[0] == version


async def test_process_items_are_listed_read_and_validated_without_a_commit(
    world: World,
) -> None:
    context, _loaded, skill = await _context(world)

    listed = await ListProcessItems().run(context, ListProcessItemsInput(kinds=None, text=None))
    kinds = {item["kind"] for item in listed.output.model_dump()["items"]}
    assert {"prompt", "skill", "step", "workflow"} <= kinds
    assert "ontology_module" not in kinds

    read = await ReadProcessItem().run(context, ReadProcessItemInput(item=skill))
    content = read.output.model_dump()["content"]
    assert content["name"] == "ontology-lookup"
    assert read.recorded_arguments["item"] == skill
    assert read.references_read == (skill,)
    assert read.result_summary["name"] == "ontology-lookup"
    line = ReadProcessItem().summarize(read.recorded_arguments, read.result_summary)
    assert line is not None
    assert skill not in line.en + line.de
    assert "ontology-lookup" in line.en + line.de
    step = next(item for item in listed.output.model_dump()["items"] if item["kind"] == "step")
    step_read = await ReadProcessItem().run(context, ReadProcessItemInput(item=step["reference"]))
    assert step_read.result_summary["name"] == "Model with the lookup skill"

    changed = {**content, "description": "Look terms up.\nTwice."}
    checked = await ValidateDefinition().run(context, ValidateDefinitionInput(content=changed))
    assert checked.output.model_dump()["valid"] is False
    fine = await ValidateDefinition().run(
        context, ValidateDefinitionInput(content={**content, "description": "Look terms up."})
    )
    assert fine.output.model_dump() == {"valid": True, "problems": []}
    head = await world.content.project_content.latest_version(world.project_id)
    assert str(head) == context.loaded.view.bindings.content_version, "nothing was committed"


async def test_authoring_reads_examples_and_shapes_but_ontology_keeps_its_own_reader(
    world: World,
) -> None:
    """Spec: PK-9 / FR-THREAD-9: read the fixtures a shape proposal must keep passing."""
    proposal = Proposal(world)
    ontology = await proposal.add(
        OntologyModuleContent(kind="ontology_module", name="Own reader", turtle=MODEL)
    )
    example = FewShotExampleContent(
        kind="few_shot_example",
        name="Fictional monk",
        input_text="A monk.",
        source=None,
        output_turtle=f"<{EX}Immo> a <{EX}Monk> .\n",
        notes="Keep passing.",
        tags=(),
    )
    example_ref = await proposal.add(example)
    shapes_ref = await proposal.add(
        ShapesContent(kind="shapes", name="Fictional shapes", turtle=MODEL)
    )
    await proposal.merge()
    context, _loaded, _skill = await _context(world)
    tool = ReadProcessItem()
    with pytest.raises(DmwError) as refused:
        await tool.run(context, ReadProcessItemInput(item=ontology))
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert (
        refused.value.message
        == "This is no process item; read ontology and questions with their tools."
    )
    read = await tool.run(context, ReadProcessItemInput(item=example_ref))
    assert read.output.model_dump()["content"] == example.model_dump(mode="json")
    assert read.references_read == (example_ref,)
    shapes = await tool.run(context, ReadProcessItemInput(item=shapes_ref))
    content = shapes.output.model_dump()["content"]
    assert content["kind"] == "shapes"
    graph = Graph().parse(data=content["turtle"], format="turtle")
    assert (URIRef(f"{EX}Person"), RDF.type, OWL.Class) in graph


@pytest.mark.parametrize("foreign_kind", [ProjectItemKind.FEW_SHOT_EXAMPLE, ProjectItemKind.STEP])
async def test_exact_reads_refuse_foreign_items_and_still_read_pinned_library_items(
    world: World,
    foreign_kind: ProjectItemKind,
) -> None:
    """Spec: S1/S2 amendments: admit supplied refs through M-3, preserving library reads."""
    foreign_content = (
        FewShotExampleContent(
            kind="few_shot_example",
            name="Private example",
            input_text="A private example.",
            source=None,
            output_turtle="",
            notes="Private.",
            tags=(),
        )
        if foreign_kind is ProjectItemKind.FEW_SHOT_EXAMPLE
        else REVIEW_STEP
    )
    foreign = await merged(world.content, ProjectId.generate(), [CreateItem(foreign_content)])
    foreign_ref = new_reference(
        foreign,
        foreign_kind,
        "Private example"
        if foreign_kind is ProjectItemKind.FEW_SHOT_EXAMPLE
        else "Review annotations",
    )
    library, version, library_step, _flow = await fictional_library(world.content)
    proposal = Proposal(world)
    await proposal.add(
        bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)})
    )
    await proposal.merge()
    context, _loaded, _skill = await _context(world)
    tool = ReadProcessItem()
    with pytest.raises(DmwError) as refused:
        await tool.run(context, ReadProcessItemInput(item=foreign_ref))
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert refused.value.details["resource_kind"] == "version_reference"
    with pytest.raises(DmwError) as usage_refused:
        await ItemUsages().run(context, ItemUsagesInput(ref=foreign_ref))
    assert usage_refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert usage_refused.value.details["resource_kind"] == "version_reference"
    for reference in (library_step, library_step.split("@")[0]):
        read = await tool.run(context, ReadProcessItemInput(item=reference))
        content = read.output.model_dump()["content"]
        assert content["definition"]["name"] == "Annotate entities"
        assert read.references_read == (library_step,)
        used = await ItemUsages().run(context, ItemUsagesInput(ref=reference))
        assert used.result_summary["name"] == "Annotate entities"
        assert library_step in used.references_read


async def test_discovery_and_reverse_usages_record_exact_bound_versions(world: World) -> None:
    context, _loaded, skill = await _context(world)
    found = await FindProcessItems().run(
        context,
        FindProcessItemsInput(query="lookup", limit=5),
    )
    body = found.output.model_dump()
    assert body["content_version"] == context.loaded.view.bindings.content_version
    hit = next(item for item in body["items"] if item["reference"] == skill)
    assert hit["kind"] == "skill"
    assert hit["description"]
    assert skill in found.references_read
    used = await ItemUsages().run(context, ItemUsagesInput(ref=skill))
    (usage,) = used.output.model_dump()["usages"]
    assert usage["name"] == "Model with the lookup skill"
    assert usage["path"] == "definition.skills[0].skill"
    assert usage["target"] == skill
    assert usage["reference"] in used.references_read
    assert skill in used.references_read
    assert used.result_summary["name"] == "ontology-lookup"


async def test_validation_sees_the_change_set_a_thread_is_bound_to(world: World) -> None:
    """A skill bundling an artifact proposed in an open change set fails against `main` but
    passes at the change set's head, the content version a revising Thread is bound to
    (RG campaign finding RGC-5)."""
    proposal = Proposal(world)
    artifact = await proposal.add(
        ArtifactContent(
            kind="artifact",
            name="Fictional conventions",
            media_type=ArtifactMediaType.MARKDOWN,
            schema="markdown",
            derived_from=(),
            content="# Conventions\n",
        )
    )
    assert proposal.view is not None
    head = proposal.view.diff.head
    bundled = {"path": "references/conventions.md", "artifact": {"item": artifact.split("@")[0]}}
    skill = {**lookup_skill().model_dump(mode="json", by_alias=True), "files": [bundled]}
    service = world.content.process_items
    item_id = ItemId.generate()

    on_main = await service.validate_definition(world.project_id, item_id, skill)
    assert [problem.message for problem in on_main] == ["No artifact has this item ID."]
    at_head = await service.validate_definition(world.project_id, item_id, skill, at_commit=head)
    assert at_head == []


async def test_the_process_graph_reads_the_bound_version_whole_or_about_one_item(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The bound is the tool's, not the library's size: a graph within it reads whole, one
    # beyond it is refused with a pointer to `about`, and `about` reads one item either way.
    context, _loaded, skill = await _context(world)
    monkeypatch.setattr(process_discovery, "MAXIMUM_GRAPH_CHARACTERS", 1)
    with pytest.raises(DmwError) as refused:
        await ReadProcessGraph().run(context, ReadProcessGraphInput())
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == "about"
    size = refused.value.details["characters"]
    monkeypatch.setattr(process_discovery, "MAXIMUM_GRAPH_CHARACTERS", size)
    whole = await ReadProcessGraph().run(context, ReadProcessGraphInput())
    body = whole.output.model_dump()
    assert body["content_version"] == context.loaded.view.bindings.content_version
    assert whole.references_read == (body["content_version"],)
    skill_id = skill.split("@", 1)[0]
    about = await ReadProcessGraph().run(context, ReadProcessGraphInput(about=skill_id))
    lines = about.output.model_dump()["n_triples"].splitlines()
    assert lines
    assert all(f"/items/{skill_id}" in line for line in lines)
    assert len(lines) < len(body["n_triples"].splitlines())
