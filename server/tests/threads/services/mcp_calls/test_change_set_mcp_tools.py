"""An agent reads a change set and answers its review (mcp-endpoint.md, Change sets;
core-skills.md CSK-6, CSK-7): `propose_change_set` stores the description,
`read_change_set` reads the state, units, checks and discussion within a budget, and
`resubmit_change_set` resubmits only a change set this Thread opened. Fictional data only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import AccountRole, Principal
from dmw.api.mcp.tool_framework import ToolContext
from dmw.api.mcp.tools.change_set_digest import ChangeSetDigest
from dmw.api.mcp.tools.change_set_proposals import ProposeChangeSet, ProposeInput
from dmw.api.mcp.tools.change_sets import (
    ReadChangeSet,
    ReadChangeSetInput,
    ResubmitChangeSet,
    ResubmitInput,
)
from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import (
    AgentStepDefinition,
    PromptContent,
    StepContent,
    StepUse,
)
from dmw.content.public.project import CreateItem, OntologyModuleContent, ProjectItemKind
from dmw.content.public.reviews import DiscussionSubject, SubjectKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ChangeSetId, ProjectId, TurnId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.public.change_set_origins import producing_entry
from dmw.threads.services.mcp_calls.mcp_tool_calls import ToolCallRecord
from tests.content.fictional_definitions import LABELS
from tests.content.process.test_project_libraries import (
    ROLE,
    bindings_artifact,
    fictional_library,
)
from tests.support import FakeMergeRules, FakePins, admit_any_pins, at
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.public.project import ChangeSetView
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

EX: Final = "https://example.invalid/fictional#"
PREFIXES: Final = f"""@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""
CORE: Final = PREFIXES + 'ex:Person a owl:Class ; rdfs:label "Person"@en .\n'
PLACES: Final = (
    PREFIXES
    + 'ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .\n'
    + 'ex:Abbey a owl:Class ; rdfs:label "Abbey"@en ; rdfs:subClassOf ex:Monastery .\n'
    + 'ex:Priory a owl:Class ; rdfs:label "Priory"@en ; rdfs:subClassOf ex:Monastery .\n'
)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _modelling_step(
    prompt: str,
    kinds: tuple[str, ...] = ("ontology_module",),
    tools: tuple[str, ...] = ("propose_change_set", "read_change_set", "resubmit_change_set"),
    description: str = "",
) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Propose the model change",
                "description": description,
                "prompt": prompt,
                "placeholders": {},
                "inputs": {},
                "skills": [],
                "tools": {
                    "dmw": list(tools),
                    "item_tools": [],
                    "skill_servers": [],
                },
                "output": {
                    "kind": "change_set",
                    "allowed_item_kinds": list(kinds),
                    "required": True,
                },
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


async def _context(world: World, kinds: tuple[str, ...] = ("ontology_module",)) -> ToolContext:
    """A running turn of a one-step Workflow whose step proposes changes of `kinds`."""
    proposal = Proposal(world)
    await proposal.add(OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE))
    prompt = await proposal.add(PromptContent(kind="prompt", name="Model", text="Model places."))
    step = await proposal.add(_modelling_step(prompt, kinds))
    pipeline = await proposal.add(workflow([use("model", step, start="automatic")]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Model the places",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        socket.push("turn.accepted", {"turn_id": at(start, "turn_id"), "attempt": 1})
        turn_id = TurnId.parse(str(at(start, "turn_id")))
        key = AgentSessionKey.parse(str(at(start, "agent_session", "key")))
        active = await wait_until(
            lambda: world.threads.tool_support.active_turn(thread_id, key),
            f"turn {turn_id} to accept tool calls",
            within=2,
        )
    return ToolContext(
        content=world.content,
        threads=world.threads,
        loaded=await world.threads.runner.load(thread_id),
        active=active,
        principal=Principal(user_id=world.host, account_role=AccountRole.MEMBER),
        pins=FakePins(),
        merge_rules=FakeMergeRules(),
        settings=world.threads.settings.mcp_endpoint,
    )


async def _propose(context: ToolContext) -> str:
    """`propose_change_set` as the endpoint runs it: the call, then its record."""
    arguments = ProposeInput.model_validate(
        {
            "title": "Add monasteries",
            "description": "Adds monasteries and their kinds. Step map: none.",
            "edits": [
                {
                    "operation": "create",
                    "content": {"kind": "ontology_module", "name": "Places", "turtle": PLACES},
                }
            ],
        }
    )
    result = await ProposeChangeSet().run(context, arguments)
    await context.threads.tool_support.record_tool_call(
        context.active,
        ToolCallRecord(
            tool="propose_change_set",
            arguments=result.recorded_arguments,
            outcome="ok",
            result_summary=result.result_summary,
            references_read=result.references_read,
            started_at="2026-10-21T09:00:00.000+00:00",
            duration_milliseconds=1,
        ),
    )
    return str(result.result_summary["change_set_id"])


async def test_a_thread_commits_to_change_sets_of_its_own_project_only(world: World) -> None:
    """Spec: content.md, `reads_for`'s refusal: a change set another project holds is answered
    as one nothing has, whatever the Thread's path records; its head and checks stay as they were.
    The Thread's own still takes a commit."""
    context, changes = await _context(world), world.content.project_change_sets
    others = await changes.propose_change_set(
        project_id=ProjectId.generate(),
        title="Another project's places",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Theirs", turtle=PLACES))
        ],
        actor=world.host,
        admit_pins=admit_any_pins,
    )
    recorded = ToolCallRecord(
        tool="propose_change_set",
        arguments={},
        outcome="ok",
        result_summary={"change_set_id": str(others.record.change_set_id)},
        references_read=(),
        started_at="2026-10-21T09:00:00.000+00:00",
        duration_milliseconds=1,
    )
    await context.threads.tool_support.record_tool_call(context.active, recorded)
    own = await changes.change_set_view(ChangeSetId.parse(await _propose(context)))
    content = {"kind": "ontology_module", "name": "More", "turtle": CORE.replace("Person", "House")}

    async def commit(to: ChangeSetView) -> None:
        named = {"change_set_id": str(to.record.change_set_id), "expected_head": str(to.diff.head)}
        edits = [{"operation": "create", "content": content}]
        arguments = ProposeInput.model_validate({"title": "More", "edits": edits, **named})
        await ProposeChangeSet().run(context, arguments)

    with pytest.raises(DmwError) as refused:
        await commit(others)
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert refused.value.details["change_set_id"] == str(others.record.change_set_id)
    after = await changes.change_set_view(others.record.change_set_id)
    assert (after.diff.head, after.check_run) == (others.diff.head, others.check_run)

    await commit(own)
    assert len((await changes.change_set_view(own.record.change_set_id)).diff.items) == 2


async def test_follow_on_proposals_keep_the_producing_run_reference(world: World) -> None:
    """Spec: P4 accepted partial: two proposals in a still-active turn retain their
    producing Run's request entry, without claiming a review subject early."""
    context = await _context(world)
    first, second = [ChangeSetId.parse(await _propose(context)) for _ in range(2)]
    for change_set in (first, second):
        view = await world.content.project_change_sets.change_set_view(change_set)
        assert view.record.origin is not None
        assert view.record.origin.thread_entries == (
            ThreadEntryRef(context.loaded.thread.thread_id, context.active.turn.request_entry),
        )
        (asked,) = view.record.origin.thread_entries
        assert producing_entry(view.record, ProjectItemKind.ARTIFACT) == asked
        assert producing_entry(view.record, ProjectItemKind.ONTOLOGY_MODULE) is None
        assert await world.content.review_subjects.find(change_set) is None


async def test_an_agent_reads_its_change_set_and_resubmits_it_after_review(
    world: World,
) -> None:
    context = await _context(world)
    change_set_id = await _propose(context)
    read = ReadChangeSet()

    first = (await read.run(context, ReadChangeSetInput(change_set_id=change_set_id))).output
    body = first.model_dump()
    assert body["description"] == "Adds monasteries and their kinds. Step map: none."
    assert (body["state"], body["opened_here"]) == ("open", True)
    assert [item["kind"] for item in body["items"]] == ["ontology_module"]
    assert body["checks"] is not None
    keys = [unit["key"] for unit in body["units"]]
    assert keys[0] == "conversation"
    assert {f"term:{EX}Abbey", f"term:{EX}Monastery", f"term:{EX}Priory"} <= set(keys)
    assert body["total_units"] == len(keys)

    small = await read.run(
        context,
        ReadChangeSetInput(change_set_id=change_set_id, limit=2, triples_per_unit=1),
    )
    page = small.output.model_dump()
    assert len(page["units"]) == 2
    assert page["next_offset"] == 2, "the next page starts after the units read"
    assert all(len(unit["added"]) <= 1 for unit in page["units"])
    assert small.references_read[0].endswith(f"@{body['head']}")

    stored = await world.content.project_change_sets.change_set_view(
        ChangeSetId.parse(change_set_id)
    )
    assert stored.record.description == body["description"], "stored, not only recorded"

    await world.content.discussions.comment(
        project_id=world.project_id,
        subject=DiscussionSubject(SubjectKind.ONTOLOGY_TERM, f"{EX}Priory"),
        body="A priory depends on an abbey; say so.",
        issue_id=None,
        at_version=None,
        change_set_id=ChangeSetId.parse(change_set_id),
        actor=world.host,
    )
    await world.content.change_sets.send_back_change_set(
        ChangeSetId.parse(change_set_id),
        reviewed_head=stored.diff.head,
        actor=world.host,
        reason="See the note on priories.",
    )
    sent_back = (await read.run(context, ReadChangeSetInput(change_set_id=change_set_id))).output
    assert isinstance(sent_back, ChangeSetDigest)
    assert sent_back.state == "sent_back"
    assert sent_back.history[-1].reason == "See the note on priories."
    (comment,) = sent_back.discussion.comments
    assert (comment.subject, comment.in_this_review) == (f"ontology_term:{EX}Priory", True)

    resubmitted = await ResubmitChangeSet().run(
        context, ResubmitInput(change_set_id=change_set_id, reason="Priories now depend on abbeys.")
    )
    assert resubmitted.output.model_dump()["state"] == "open"
    with pytest.raises(DmwError) as again:
        await ResubmitChangeSet().run(
            context, ResubmitInput(change_set_id=change_set_id, reason="Once more.")
        )
    assert again.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_only_a_change_set_this_thread_opened_is_resubmitted(world: World) -> None:
    context = await _context(world)
    elsewhere = await world.content.project_change_sets.propose_change_set(
        project_id=world.project_id,
        title="Someone else's places",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Ours", turtle=PLACES))
        ],
        actor=world.host,
        admit_pins=admit_any_pins,
    )
    change_set_id = str(elsewhere.record.change_set_id)

    read = await ReadChangeSet().run(context, ReadChangeSetInput(change_set_id=change_set_id))
    assert read.output.model_dump()["opened_here"] is False
    with pytest.raises(DmwError) as refused:
        await ResubmitChangeSet().run(
            context, ResubmitInput(change_set_id=change_set_id, reason="Not mine to resubmit.")
        )
    assert refused.value.code is ErrorCode.TOOL_NOT_ALLOWED


async def test_proposal_tool_passes_the_client_key_to_content(world: World) -> None:
    context = await _context(world)
    tool = ProposeChangeSet()
    arguments = ProposeInput.model_validate(
        {
            "title": "Retry the fictional proposal",
            "client_key": "fictional-capture-1",
            "edits": [
                {
                    "operation": "create",
                    "content": {
                        "kind": "ontology_module",
                        "name": "Places",
                        "turtle": PLACES,
                    },
                }
            ],
        }
    )
    first = await tool.run(context, arguments)
    again = await tool.run(context, arguments)
    assert again.output == first.output
    assert again.recorded_arguments["client_key"] == "fictional-capture-1"
    stored = await world.content.project_change_sets.change_set_view(
        ChangeSetId.parse(str(first.result_summary["change_set_id"]))
    )
    assert stored.record.client_key == "fictional-capture-1"
    assert stored.record.proposal_ready
    with pytest.raises(DmwError) as refused:
        await tool.run(
            context,
            arguments.model_copy(
                update={
                    "change_set_id": str(stored.record.change_set_id),
                    "expected_head": str(stored.diff.head),
                }
            ),
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE


async def test_a_turn_may_derive_only_if_it_may_change_every_kind_the_derivation_writes(
    world: World,
) -> None:
    """Spec: PK-12 brief item 1, the allowed kinds (Sol R1 S1): module B asks the turn about
    every item a derivation writes once expanded. A library prompt derived within the
    library's Workflow also writes the step that pins it, so a turn that may change prompts,
    Workflows and artifacts but not steps is refused; the prompt's copy alone is a prompt."""
    library, version, step, flow = await fictional_library(world.content)
    pinning = Proposal(world)
    await pinning.add(bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)}))
    await pinning.merge()
    annotate = (await world.content.process_items.open_step(VersionRef.parse(step))).definition
    assert isinstance(annotate, AgentStepDefinition)
    context = await _context(world, kinds=("prompt", "workflow", "artifact"))

    def derive(within: str | None) -> ProposeInput:
        changed = PromptContent(kind="prompt", name="Annotate", text="Mark every place name.")
        edit: dict[str, JsonValue] = {
            "operation": "derive",
            "source": annotate.prompt,
            "content": changed.model_dump(mode="json"),
            "within": within,
        }
        return ProposeInput.model_validate({"title": "Derive the prompt", "edits": [edit]})

    with pytest.raises(DmwError) as refused:
        await ProposeChangeSet().run(context, derive(flow))
    copied = await ProposeChangeSet().run(context, derive(None))

    assert refused.value.code is ErrorCode.TOOL_NOT_ALLOWED
    assert refused.value.details["item_kinds"] == "step"
    assert copied.result_summary["outcome"] == "proposed"
    assert copied.result_summary["items"] == 1


async def test_an_agent_derives_within_the_workflow_its_request_names_not_its_own(
    world: World,
) -> None:
    """Spec: PK12-J1 as corrected (VF0-J2-02): an agent in a Thread that changes the process
    derives a library step within the Workflow its request is about, which isn't the Workflow
    its own Thread runs. The tool hands that `within` to module B as given, so the change set
    holds the step's copy and the copy of that Workflow, and leaves the Thread's own Workflow
    alone."""
    library, version, _step, flow = await fictional_library(world.content)
    pinning = Proposal(world)
    labels = await pinning.add(LABELS)
    await pinning.add(
        bindings_artifact(
            ModuleKind.PROJECT,
            libraries={str(library): str(version)},
            roles={ROLE: labels.split("@", maxsplit=1)[0]},
        )
    )
    await pinning.merge()
    context = await _context(world, kinds=("step", "workflow", "artifact"))
    review = (await world.content.process_items.open_workflow(VersionRef.parse(flow))).steps[1]
    assert isinstance(review, StepUse)
    stored = await world.content.process_items.open_step(VersionRef.parse(review.step))
    changed = stored.model_copy(
        update={"definition": stored.definition.model_copy(update={"description": "Check twice."})}
    )
    edit: dict[str, JsonValue] = {
        "operation": "derive",
        "source": review.step,
        "content": changed.model_dump(mode="json"),
        "within": flow,
    }

    result = await ProposeChangeSet().run(
        context, ProposeInput.model_validate({"title": "Improve the review", "edits": [edit]})
    )

    assert result.result_summary["outcome"] == "proposed"
    change_set_id = result.result_summary["change_set_id"]
    assert isinstance(change_set_id, str)
    view = await world.content.project_change_sets.change_set_view(ChangeSetId.parse(change_set_id))
    kinds = sorted((item.kind.value, item.change.value) for item in view.diff.items)
    assert kinds == [("step", "added"), ("workflow", "added")]
    (flow_copy,) = (item.new for item in view.diff.items if item.kind.value == "workflow")
    (step_copy,) = (item.new for item in view.diff.items if item.kind.value == "step")
    assert flow_copy is not None
    assert step_copy is not None
    derived = await world.content.process_items.open_workflow(flow_copy)
    assert derived.derived_from_workflows == (VersionRef.parse(flow),)
    review_now = derived.steps[1]
    assert isinstance(review_now, StepUse)
    assert review_now.step == str(step_copy)


async def test_an_agent_pins_a_library_only_as_module_a_admits(world: World) -> None:
    """Pinning a library is module A's to admit (JD-2), for an agent as for the HTTP
    routes: a proposal and a commit that pin it are refused when A refuses, and admitted
    ones name the Thread's project and the library."""
    library, version, _step, _flow = await fictional_library(world.content)
    context = await _context(world, kinds=("artifact", "ontology_module"))
    admitting = FakePins()
    admitted = replace(context, pins=admitting)
    refused = replace(context, pins=FakePins(refused=frozenset({library})))
    pinned = bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)})
    pin = {"operation": "create", "content": pinned.model_dump(mode="json", by_alias=True)}

    with pytest.raises(DmwError) as proposing:
        await ProposeChangeSet().run(
            refused, ProposeInput.model_validate({"title": "Pin it", "edits": [pin]})
        )
    change_set_id = await _propose(admitted)
    opened = await world.content.project_change_sets.change_set_view(
        ChangeSetId.parse(change_set_id)
    )
    commit = {
        "title": "Pin it",
        "change_set_id": change_set_id,
        "expected_head": str(opened.diff.head),
        "edits": [pin],
    }
    with pytest.raises(DmwError) as committing:
        await ProposeChangeSet().run(refused, ProposeInput.model_validate(commit))
    await ProposeChangeSet().run(admitted, ProposeInput.model_validate(commit))

    assert proposing.value.code is ErrorCode.PERMISSION_DENIED
    assert committing.value.code is ErrorCode.PERMISSION_DENIED
    assert admitting.asked[-1] == (world.project_id, frozenset({library}))
