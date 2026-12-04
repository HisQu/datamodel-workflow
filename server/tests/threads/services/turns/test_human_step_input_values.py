"""Input values on a requested human step (ADR-0032 D7 extended to human steps; built
provisionally, awaiting acceptance): a value fills the human step's declared input and the
`human_step_requested` entry freezes it; a value for no declared input is refused as a
field problem, and a required input the Workflow exposes (ADR-0032 D3) but the run leaves
empty keeps the step unasked.
Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepContent, WorkflowInputDeclaration
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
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


def _edit_step() -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Edit a fictional item",
                "description": "A participant edits the item the run names.",
                "instructions": "Edit the item.",
                "inputs": {"item": {"accepts": ["text"], "required": True}},
                "response": {"kind": "text"},
            },
        }
    )


async def _started(world: World) -> LoadedThread:
    proposal = Proposal(world)
    step = await proposal.add(_edit_step())
    exposing = workflow([use("edit", step, start="on_request")]).model_copy(
        update={"declared_inputs": (_ITEM_INPUT,)}
    )
    pipeline = await proposal.add(exposing)
    version = await proposal.merge()
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Edit a fictional item",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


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
