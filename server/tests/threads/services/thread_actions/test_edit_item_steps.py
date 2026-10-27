"""Spec: ADR-0031 D2, "Edit an item" (built provisionally, awaiting acceptance). The web app
starts the Thread, runs the on-request edit step with the item's exact version as its value,
and answers it with the change set the person saved; the review step that follows claims
that change set's review subject for this Thread. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent, StepContent, WorkflowInputDeclaration
from dmw.content.public.project import CreateItem
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.turn_entries import ChangeSetResult
from tests.support import admit_any_pins
from tests.threads.process_support import (
    Proposal,
    change_set_review_step,
    merge_step,
    use,
    workflow,
)

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_ITEM_INPUT: Final = WorkflowInputDeclaration.model_validate(
    {
        "name": "item",
        "accepts": [{"type": "https://w3id.org/hisqu/dmw/process#Text"}],
        "required": True,
        "label": "Item",
        "description": "The exact version of the item to edit.",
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
                "name": "Edit the item",
                "description": "A person edits one item version.",
                "instructions": "Edit the item and save.",
                "inputs": {"item": {"accepts": ["text"], "required": True}},
                "response": {"kind": "propose_change"},
            },
        }
    )


async def test_the_edit_step_takes_the_item_and_the_persons_change_set(world: World) -> None:
    proposal = Proposal(world)
    edit = await proposal.add(_edit_step())
    review = await proposal.add(change_set_review_step())
    merge = await proposal.add(merge_step())
    edited = await proposal.add(
        PromptContent(kind="prompt", name="Fictional prompt", text="Describe the register.")
    )
    shipped = workflow(
        [
            use("edit", edit, start="on_request"),
            use("review", review, {"change_set": {"from_step": "edit", "part": "result"}}),
            use("merge", merge, {"change_set": {"from_step": "review", "part": "result"}}),
        ]
    ).model_copy(update={"declared_inputs": (_ITEM_INPUT,)})
    pipeline = await proposal.add(shipped)
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Edit a fictional prompt",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="edit-start",
    )
    thread_id = loaded.thread.thread_id
    assert (await world.threads.runner.load(thread_id)).view.open_human_step is None

    request = await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key="edit",
        step=None,
        input_entries={},
        input_values={"item": edited},
        client_key="edit-run",
        actor=world.host,
    )
    assert isinstance(request.payload, HumanStepRequestedPayload)
    assert request.payload.inputs[0].text == edited

    saved = await world.content.project_change_sets.propose_change_set(
        project_id=world.project_id,
        title="Edit the fictional prompt",
        edits=[
            CreateItem(
                PromptContent(kind="prompt", name="Another fictional prompt", text="Name it.")
            )
        ],
        actor=world.host,
        admit_pins=admit_any_pins,
    )
    change_set_id = saved.record.change_set_id
    await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=request.number,
        comment=None,
        choice=None,
        result=ChangeSetResult(
            output_kind="change_set", change_set_id=str(change_set_id), head=str(saved.diff.head)
        ),
        client_key="edit-answer",
        actor=world.host,
    )

    after = await world.threads.runner.load(thread_id)
    assert after.view.open_human_step is not None
    assert after.view.open_human_step.step_key == "review"
    subject = await world.content.review_subjects.find(ChangeSetId.parse(str(change_set_id)))
    assert subject is not None
    assert subject.thread_id == thread_id
