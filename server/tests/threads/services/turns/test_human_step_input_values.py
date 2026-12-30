"""Input values on a requested human step (ADR-0032 D7 extended to human steps):
a value fills the human step's declared input and the
`human_step_requested` entry freezes it; a value for no declared input is refused as a
field problem, and a required input the Workflow exposes (ADR-0032 D3) but the run leaves
empty keeps the step unasked. Saved as a Workflow (reviews.md R-8), the finished Run's input is
open again: a Run of what was saved asks for it and runs with what it is given then. Kept as a
default (PRV-198), it fills the input beside one still asked for, unless another value is given.
Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepContent, StepStart, WorkflowInputDeclaration
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind, WorkflowPick
from dmw.threads.domain.entries import HumanStepRequestedPayload
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ITEM: Final = "fictional-item@0123456789abcdef0123456789abcdef01234567"
_ITEM_INPUT: Final = WorkflowInputDeclaration.model_validate(
    {
        "name": "item",
        "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
        "required": True,
        "label": "Item",
        "description": "The item version to edit.",
        "destination": "edit.item",
    }
)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _edit_step(*others: str) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Edit a fictional item",
                "description": "A participant edits the item the run names.",
                "instructions": "Edit the item.",
                "inputs": {
                    slot: {"accepts": ["text"], "required": True} for slot in ("item", *others)
                },
                "response": {"kind": "text"},
            },
        }
    )


async def _started(world: World, *others: str, default: str | None = None) -> LoadedThread:
    proposal = Proposal(world)
    step = await proposal.add(_edit_step(*others))
    asked = (
        _ITEM_INPUT.model_copy(update={"default": default}),
        *(
            _ITEM_INPUT.model_copy(update={"name": slot, "destination": f"edit.{slot}"})
            for slot in others
        ),
    )
    exposing = workflow([use("edit", step, start="on_request")]).model_copy(
        update={"declared_inputs": asked}
    )
    pipeline = await proposal.add(exposing)
    return await _run_of(world, pipeline, str(await proposal.merge()), "start")


async def _run_of(world: World, pipeline: str, version: str, key: str) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Edit a fictional item",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": version}),
        settings=world.settings(),
        actor=world.host,
        client_key=key,
    )


async def _requested(world: World, loaded: LoadedThread) -> tuple[int, HumanStepRequestedPayload]:
    path = (await world.threads.runner.load(loaded.thread.thread_id)).path
    (found,) = (
        (entry.number, entry.payload)
        for entry in path
        if isinstance(entry.payload, HumanStepRequestedPayload)
    )
    return found


async def _request(world: World, loaded: LoadedThread, key: str, values: dict[str, str]) -> None:
    await world.threads.conversation.request_turn(
        loaded.thread.thread_id,
        turn_kind=TurnKind.STEP,
        step_key="edit",
        step=None,
        input_entries={},
        input_values=dict(values),
        client_key=key,
        actor=world.host,
    )


async def test_a_human_step_takes_its_declared_values_and_freezes_them(world: World) -> None:
    loaded = await _started(world)

    with pytest.raises(DmwError) as unknown:
        await _request(world, loaded, "run-unknown", {"item": ITEM, "colour": "blue"})
    assert unknown.value.code is ErrorCode.INVALID_VALUE
    assert unknown.value.details["field"] == "input_values.colour"
    assert unknown.value.details["rule"] == "unknown_input"

    with pytest.raises(DmwError) as missing:
        await _request(world, loaded, "run-empty", {})
    assert missing.value.code is ErrorCode.INVALID_VALUE
    assert missing.value.details["field"] == "input_values.item"
    assert missing.value.details["rule"] == "missing_input"

    await _request(world, loaded, "run-item", {"item": ITEM})
    path = (await world.threads.runner.load(loaded.thread.thread_id)).path
    (requested,) = [
        entry.payload for entry in path if isinstance(entry.payload, HumanStepRequestedPayload)
    ]
    (item,) = requested.inputs
    assert item.slot == "item"
    assert item.text == ITEM
    assert item.from_entry is None
    assert item.value is not None
    assert item.value.model_dump(mode="json")["value"] == ITEM


async def _saved(world: World, ran: LoadedThread, *keep: str) -> tuple[str, str]:
    """The Run's answered step saved and merged as a Workflow: it, and the content holding it."""
    asked, _ = await _requested(world, ran)
    await world.threads.conversation.record_human_input(
        ran.thread.thread_id,
        answers_entry=asked,
        comment="Edited.",
        choice=None,
        result=None,
        client_key="answer",
        actor=world.host,
    )
    offer = await world.threads.workflow_saving.save_offer(ran.thread.thread_id)
    saved = await world.threads.workflow_saving.save_as_workflow(
        ran.thread.thread_id,
        saved_at=offer.saved_at,
        picks=[
            WorkflowPick(item.entry_number, None, StepStart.ON_REQUEST, keep)
            for item in offer.candidates
        ],
        name="Edit once more",
        description="",
        actor=world.host,
    )
    view = saved.change_set
    (made,) = (str(i.new) for i in view.diff.items if i.kind is ProjectItemKind.WORKFLOW)
    await world.content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=world.host, reason="Saved."
    )
    return made, str(await world.content.project_content.latest_version(world.project_id))


async def test_a_run_of_what_was_saved_asks_for_the_input_given_by_hand(world: World) -> None:
    ran, other = await _started(world), ITEM.replace("fictional", "another")
    await _request(world, ran, "run-item", {"item": ITEM})

    again = await _run_of(world, *await _saved(world, ran), "again")

    with pytest.raises(DmwError) as missing:
        await _request(world, again, "again-empty", {})
    assert missing.value.details["field"] == "input_values.item"
    assert missing.value.details["rule"] == "missing_input"
    await _request(world, again, "again-item", {"item": other})
    _, requested = await _requested(world, again)
    assert [(item.slot, item.text) for item in requested.inputs] == [("item", other)]


@pytest.mark.parametrize("by", ["hand", "the Workflow's default"])
async def test_a_run_of_what_was_saved_starts_with_the_value_kept(world: World, by: str) -> None:
    """Whether a person typed it or the Workflow the Run followed gave it: the request holds it.
    The input beside it is asked for again."""
    kept, other = "The harbours of Sonstwo", "The harbours of Valdoria"
    ran = await _started(world, "note", default=None if by == "hand" else kept)
    typed = {"item": kept} if by == "hand" else {}
    await _request(world, ran, "run-item", {**typed, "note": "First"})
    made, version = await _saved(world, ran, "item")

    for key, given, runs_with in (("kept", {}, kept), ("changed", {"item": other}, other)):
        again = await _run_of(world, made, version, key)
        with pytest.raises(DmwError) as missing:
            await _request(world, again, f"{key}-empty", given)
        assert missing.value.details["field"] == "input_values.note"
        await _request(world, again, f"{key}-item", {**given, "note": "Second"})
        _, requested = await _requested(world, again)
        texts = {item.slot: item.text for item in requested.inputs}
        assert texts == {"item": runs_with, "note": "Second"}
