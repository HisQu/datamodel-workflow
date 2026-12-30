"""Spec: process-governance.md, "Reference scope" (M-3, JD-2): the examples a person names for a
tool step are read as the Run's project's own, in the step the server runs (the ontology slice)
and in what a PC's tool is given (derived records): another project's is refused as one nothing
has. Over a disposable MongoDB with a fake connector; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.public.project import CreateItem, OntologyModuleContent, ProjectItemKind
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId
from dmw.threads import TurnKind
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import StepOutputPayload
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.content.process.test_project_libraries import merged
from tests.content.project.library_shelf import example
from tests.content.project.test_named_items import MODEL
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    subject_input,
    tool_step,
    use,
    workflow,
)
from tests.threads.services.tool_turns.test_tool_turns import _entries, _start
from tests.threads.waiting import wait_for_item

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

RANK_TOOL = TOOL_FILE.replace(
    '[inputs.units]\n// accepts = ["text_units"]\n// required = true',
    '[inputs.candidates]\n// accepts = ["item_refs", "text_units"]\n// required = false\n//\n'
    '// [inputs.records]\n// accepts = ["text_units"]\n// required = true',
)


def _reading(name: str, **others: JsonValue) -> dict[str, JsonValue]:
    """A step's inputs: the slot `name`, which a person fills, and `others`."""
    return {
        "inputs": {name: {"source": "input", "input": name}, **others},
        "input_slots": {name: {"accepts": ["item_refs"], "required": False}},
    }


async def _run(world: World) -> tuple[LoadedThread, str]:
    """A Run whose steps slice the ontology and rank examples, on request; an own example."""
    proposal = Proposal(world)
    await proposal.add(OntologyModuleContent(kind="ontology_module", name="Terms", turtle=MODEL))
    own = await proposal.add(example("Own example", "Petition"))
    tool = await proposal.add(parse_tool(RANK_TOOL.encode()).content)
    text = subject_input()
    assert isinstance(text, dict)
    slicing = await proposal.add(
        tool_step(
            "builtin:select_ontology_slice@1",
            name="Slice",
            **_reading("examples", text=text["units"]),
        )
    )
    selector: JsonValue = {
        "kind": "derived_records",
        "version": 1,
        "record_kind": "corpus-vectors/1",
        "documents_of": "candidates",
    }
    records: JsonValue = {"source": "selector", "selector": selector}
    ranking = await proposal.add(
        tool_step(tool, name="Rank", **_reading("candidates", records=records))
    )
    steps = [use("slice", slicing, start="on_request"), use("rank", ranking, start="on_request")]
    pipeline = await proposal.add(workflow(steps))
    return await _start(world, pipeline, await proposal.merge()), own


async def test_a_step_reads_the_named_examples_of_its_runs_project(processes_world: World) -> None:
    world = processes_world
    loaded, own = await _run(world)
    stranger = await merged(
        world.content, ProjectId.generate(), [CreateItem(example("Other", "Lantern"))]
    )
    theirs = new_reference(stranger, ProjectItemKind.FEW_SHOT_EXAMPLE, "Other")
    miss = {"resource_kind": "version_reference", "reference": theirs}

    async def request(step_key: str, name: str, reference: str) -> ThreadEntry:
        return await world.threads.conversation.request_turn(
            loaded.thread.thread_id,
            turn_kind=TurnKind.STEP,
            step_key=step_key,
            step=None,
            input_entries={},
            input_values={name: [{"ref": reference, "score": 0.5}]},
            client_key=f"{step_key}-{reference[-8:]}",
            actor=world.host,
        )

    async def sliced(reference: str) -> tuple[ToolTurnFinishedPayload, str]:
        """How the slice step ended, and the outputs it recorded."""
        asked = await request("slice", "examples", reference)
        done = await wait_for_item(
            lambda: _entries(world, loaded),
            lambda entry: (
                isinstance(entry.payload, ToolTurnFinishedPayload)
                and entry.payload.request_entry == asked.number
            ),
            "the end of the slice step",
        )
        assert isinstance(done.payload, ToolTurnFinishedPayload)
        outputs = [entry.payload for entry in await _entries(world, loaded)]
        return done.payload, str([each for each in outputs if isinstance(each, StepOutputPayload)])

    async with connected(world, features=[TOOL_RUNS]):
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        with pytest.raises(DmwError) as refused:
            await request("rank", "candidates", theirs)
        assert refused.value.details == miss

        ended, outputs = await sliced(theirs)
        assert ended.problem is not None
        assert (ended.problem.details, outputs) == (miss, "[]")
        ended, outputs = await sliced(own)
        assert ended.problem is None
        assert "used by 1 of 1 similar examples" in outputs

        given = (await request("rank", "candidates", own)).payload
    assert isinstance(given, ToolTurnRequestedPayload)
    records = given.run.inputs["records"].value
    assert at(records, "scope", "left_out") == [{"item": own, "reason": "no_document"}]
