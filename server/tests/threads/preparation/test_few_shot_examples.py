"""`few_shot_examples@1` (vector-search.md V-7, Q-69): tagged examples become `text_units`
for a similarity tool; the ranking that tool records fills an agent step's prompt with
those examples, best first, at the exact versions ranked; a ranking naming anything but
a few-shot example of the project is refused. The rendering ladder drops notes, then
examples from the end. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import (
    FewShotExamplesSelector,
    PromptContent,
    StepContent,
    StepStart,
    StepUse,
)
from dmw.content.public.project import (
    FewShotExampleContent,
    OntologyModuleContent,
    ProjectItemKind,
)
from dmw.kernel.refs import VersionRef
from dmw.threads import WorkflowPick
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import PlaceholderUse, TurnRequestedPayload
from dmw.threads.preparation.few_shot_examples import (
    NO_EXAMPLES,
    FewShotExample,
    FewShotExampleReader,
    example_counts,
    example_levels,
)
from dmw.threads.preparation.prompt_parts import FilledPart
from tests.content.mongo_support import mongo_test_settings
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.support import at
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
from tests.threads.support import threads_settings_toml
from tests.threads.tool_run_support import finish_run, input_value
from tests.threads.waiting import wait_for_item

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content.public.project import ItemContent
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ThreadId
    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads import LoadedThread
    from tests.threads.support import World

TURTLE: Final = "@prefix ex: <http://example.invalid/few-shot#> .\nex:{name} a ex:Petition .\n"


@pytest.fixture
def threads_settings(tmp_path: Path) -> DmwSettings:
    settings = mongo_test_settings(tmp_path, extra_configuration=threads_settings_toml())
    return settings.model_copy(
        update={"content": settings.content.model_copy(update={"maximum_listed_items": 2})}
    )


def _example(name: str, tags: tuple[str, ...], notes: str = "") -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name=name,
        input_text=f"{name}: a fictional petition from Sonstwo.",
        source=None,
        output_turtle=TURTLE.format(name=name),
        notes=notes,
        tags=tags,
    )


def _examples_selector(examples: JsonValue, maximum: int = 5) -> JsonValue:
    return {
        "source": "selector",
        "selector": {
            "kind": "few_shot_examples",
            "version": 1,
            "examples": examples,
            "maximum_examples": maximum,
            "include_notes": True,
        },
    }


def _ranking_tool() -> ItemContent:
    """A fictional similarity tool: candidate units in, a ranking out."""
    text = TOOL_FILE.replace('name = "expand_abbreviations"', 'name = "rank_examples"')
    text = text.replace(
        '// [outputs.expanded]\n// kind = "text_units"',
        '// [outputs.ranking]\n// kind = "item_refs"',
    )
    return parse_tool(text.encode()).content


def _modelling_step(prompt: str) -> StepContent:
    definition: JsonValue = {
        "kind": "agent",
        "name": "Model the entry",
        "description": "",
        "prompt": prompt,
        "placeholders": {
            "examples": _examples_selector({"source": "ranking", "input": "similar"}, 2),
        },
        "inputs": {"similar": {"accepts": ["item_refs"], "required": True}},
        "skills": [],
        "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
        "output": {"kind": "text"},
        "session": {"mode": "thread"},
        "context_compaction": {"method": "none", "version": 1, "parameters": {}},
        "requirements": [],
        "limits": None,
    }
    return StepContent.model_validate({"kind": "step", "definition": definition})


async def _start(world: World, pipeline: str, version: CollectionVersionRef) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Choose similar examples",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="few-shot",
    )


async def _wires_once_saved(
    world: World, thread_id: ThreadId
) -> dict[str, dict[str, tuple[str, str]]]:
    """The Run saved as a Workflow with every step it offers: each step's wires."""
    saving = world.threads.workflow_saving
    offer = await saving.save_offer(thread_id)
    saved = await saving.save_as_workflow(
        thread_id,
        saved_at=offer.saved_at,
        picks=[WorkflowPick(i.entry_number, None, StepStart.AUTOMATIC) for i in offer.candidates],
        name="Rank and model again",
        description="",
        actor=world.host,
    )
    (made,) = (i for i in saved.change_set.diff.items if i.kind is ProjectItemKind.WORKFLOW)
    assert made.new is not None
    steps = (await world.content.process_items.open_workflow(made.new)).steps
    return {
        use.key: {slot: (wire.from_step, wire.part) for slot, wire in use.input_bindings.items()}
        for use in steps
        if isinstance(use, StepUse)
    }


def test_the_ladder_drops_notes_then_examples_from_the_end() -> None:
    reference = VersionRef.parse(f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@{'1' * 40}")
    examples = (
        FewShotExample(reference, _example("First", (), notes="Keep the date.")),
        FewShotExample(reference, _example("Second", ())),
    )

    levels = example_levels(examples, include_notes=True)

    assert len(levels) == 4
    assert levels[0].startswith("--- EXAMPLE 1: First ---\n\n[SOURCE TEXT]\nFirst: a fictional")
    assert "[EXPECTED OUTPUT]\nTurtle:\n```ttl\n@prefix ex:" in levels[0]
    assert "[NOTES]\nKeep the date." in levels[0]
    assert "--- END EXAMPLE 2 ---" in levels[0]
    assert "[NOTES]" not in levels[1]
    assert "EXAMPLE 2" in levels[1]
    assert "EXAMPLE 2" not in levels[2]
    assert levels[3] == NO_EXAMPLES


@pytest.mark.parametrize("include_notes", [True, False])
def test_a_shrunk_prompts_part_shows_the_examples_its_text_holds(include_notes: bool) -> None:  # noqa: FBT001 - pytest passes it by name
    """Spec: the #230/#231 review of 25 Nov, R2-05: where compaction drops examples, the part
    names the examples its text still holds, one source for what a preview counts, and keeps
    every example it read as provenance."""
    examples = tuple(
        FewShotExample(
            VersionRef.parse(f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@{str(index) * 40}"),
            _example(f"Example {index}", (), notes="Keep the date."),
        )
        for index in range(1, 6)
    )
    read = tuple(str(example.reference) for example in examples)
    filled = FilledPart(
        texts=example_levels(examples, include_notes=include_notes),
        use=PlaceholderUse(
            placeholder="examples",
            source="selector",
            selector_kind="few_shot_examples",
            selector_version=1,
            references_read=read,
            input_entry=None,
            reduction_level=0,
        ),
        label_list=None,
        kept=example_counts(len(examples), include_notes=include_notes),
    )

    for level in range(len(filled.texts)):
        part = filled.part(level, "similar")
        assert part.text is not None
        assert part.text.count("--- EXAMPLE ") == len(part.references_shown), level
        assert part.references_shown == read[: len(part.references_shown)]
        assert part.use.references_read == read


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_tagged_examples_below_the_listing_limit(world: World) -> None:
    """Spec: SOT-10a fix 1: small B pages retain tag filtering, order and maximum."""
    proposal = Proposal(world)
    await proposal.add(_example("Untagged", ("other",)))
    first = await proposal.add(_example("First", ("modelling",)))
    await proposal.add(_example("Second", ("modelling",)))
    version = await proposal.merge()
    selector = FewShotExamplesSelector.model_validate(
        at(_examples_selector({"source": "tags", "tags": ["modelling"]}, 1), "selector")
    )
    examples = await FewShotExampleReader(world.content).examples(version, selector, None)
    assert [str(example.reference) for example in examples] == [first]


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_tagged_examples_are_ranked_and_the_ranking_fills_the_prompt(
    processes_world: World,
) -> None:
    world = processes_world
    proposal = Proposal(world)
    first = await proposal.add(_example("First", ("modelling",), notes="Mind the date."))
    second = await proposal.add(_example("Second", ("modelling", "people")))
    await proposal.add(_example("Untagged", ("annotation",)))
    await proposal.add(_example("Retired", ("modelling",)))  # uses a retired term: left out
    await proposal.add(
        OntologyModuleContent(
            kind="ontology_module",
            name="Few-shot terms",
            turtle="@prefix owl: <http://www.w3.org/2002/07/owl#> . "
            "<http://example.invalid/few-shot#Retired> a owl:Class ; owl:deprecated true .",
        )
    )
    tool = await proposal.add(_ranking_tool())
    rank = await proposal.add(
        tool_step(
            tool,
            inputs={"units": _examples_selector({"source": "tags", "tags": ["modelling"]})},
        )
    )
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Model", text="Model it like these:\n{examples}")
    )
    model = await proposal.add(_modelling_step(prompt))
    pipeline = await proposal.add(
        workflow(
            [
                use("rank", rank),
                use("model", model, {"similar": {"from_step": "rank", "part": "ranking"}}),
            ]
        )
    )
    loaded = await _start(world, pipeline, await proposal.merge())

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        units = input_value(start, "units")
        assert isinstance(units, list)
        assert [at(unit, "unit") for unit in units] == [first, second]
        entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
        (requested,) = (
            e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload)
        )
        assert requested.run.inputs["units"].kind.value == "text_units", "the kind the server keeps"
        ranking: JsonValue = [{"ref": second, "score": 0.91}, {"ref": first, "score": 0.42}]
        await finish_run(socket, start, {"ranking": ranking})
        await wait_for_item(
            lambda: world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200),
            lambda entry: isinstance(entry.payload, TurnRequestedPayload),
            "the following agent turn's prompt",
        )
        await socket.wait_for("turn.start", count=2)
        turn_id = str(at(socket.of_type("turn.start")[1], "payload", "turn_id"))
        message_id = socket.push("turn.finished", finished_payload(turn_id))
        await socket.wait_for("turn.finished.ack", in_reply_to=message_id)

    # Saved as a Workflow (reviews.md R-8), the examples' slot is wired to that ranking again.
    wired = await _wires_once_saved(world, loaded.thread.thread_id)
    assert wired == {"rank": {}, "model": {"similar": ("rank", "ranking")}}

    loaded = await world.threads.runner.load(loaded.thread.thread_id)
    tool_request = next(
        e.payload for e in loaded.path if isinstance(e.payload, ToolTurnRequestedPayload)
    )
    assert tool_request.versions_used.inputs[0].references_read == (first, second)
    request = next(e.payload for e in loaded.path if isinstance(e.payload, TurnRequestedPayload))
    text = next(block.text for block in request.input if block.purpose == "step_prompt")
    assert text.index("EXAMPLE 1: Second") < text.index("EXAMPLE 2: First")
    assert "[NOTES]\nMind the date." in text
    assert "Untagged" not in text
    (examples_use,) = request.versions_used.placeholders
    assert examples_use.selector_kind == "few_shot_examples"
    assert examples_use.references_read == (second, first)
    assert examples_use.input_entry is not None
    assert examples_use.input_entry in request.versions_used.input_entries


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_ranking_naming_no_few_shot_example_is_refused(processes_world: World) -> None:
    world = processes_world
    proposal = Proposal(world)
    await proposal.add(_example("First", ("modelling",)))
    tool = await proposal.add(_ranking_tool())
    rank = await proposal.add(
        tool_step(
            tool,
            inputs={"units": _examples_selector({"source": "tags", "tags": ["modelling"]})},
        )
    )
    prompt = await proposal.add(PromptContent(kind="prompt", name="Model", text="{examples}"))
    model = await proposal.add(_modelling_step(prompt))
    pipeline = await proposal.add(
        workflow(
            [
                use("rank", rank),
                use("model", model, {"similar": {"from_step": "rank", "part": "ranking"}}),
            ]
        )
    )
    loaded = await _start(world, pipeline, await proposal.merge())

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        ranking: JsonValue = [{"ref": tool, "score": 0.9}]
        await finish_run(socket, start, {"ranking": ranking})
        await wait_for_item(
            lambda: world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200),
            lambda entry: isinstance(entry.payload, ProblemPayload),
            "the refused few-shot ranking's problem",
        )

    loaded = await world.threads.runner.load(loaded.thread.thread_id)
    problems = [e.payload for e in loaded.path if isinstance(e.payload, ProblemPayload)]
    assert [problem.problem.code for problem in problems] == ["resource_not_found"]
    assert problems[0].concerns.step_key == "model"
    # Runner._or_problem returns a preparation problem instead of a dispatchable draft.
    assert not any(isinstance(e.payload, TurnRequestedPayload) for e in loaded.path)
