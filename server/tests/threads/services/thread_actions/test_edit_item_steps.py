"""Spec: ADR-0031 D2, "Edit an item". The web app starts the Thread with the item's exact
version as the edit step's value, which asks that person step at once (F33), and answers it
with the change set the person saved; the review step that follows claims that change set's
review subject for this Thread, and the Threads list files the Thread under the item it
edits. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import (
    PromptContent,
    StepContent,
    WorkflowInputDeclaration,
    WorkflowPurpose,
)
from dmw.content.public.project import CreateItem
from dmw.kernel.ids import ChangeSetId, ItemId
from dmw.kernel.refs import VersionRef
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
        "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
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


async def _edit_pipeline(proposal: Proposal) -> str:
    """The "Edit an item" Workflow: edit, review, merge."""
    edit = await proposal.add(_edit_step())
    review = await proposal.add(change_set_review_step())
    merge = await proposal.add(merge_step())
    shipped = workflow(
        [
            use("edit", edit, start="on_request"),
            use("review", review, {"change_set": {"from_step": "edit", "part": "result"}}),
            use("merge", merge, {"change_set": {"from_step": "review", "part": "result"}}),
        ]
    ).model_copy(update={"declared_inputs": (_ITEM_INPUT,), "purpose": WorkflowPurpose.EDIT_ITEM})
    return await proposal.add(shipped)


async def test_the_edit_step_takes_the_item_and_the_persons_change_set(world: World) -> None:
    proposal = Proposal(world)
    pipeline = await _edit_pipeline(proposal)
    edited = await proposal.add(
        PromptContent(kind="prompt", name="Fictional prompt", text="Describe the register.")
    )
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Edit a fictional prompt",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="edit-start",
        input_values={"item": edited},
    )
    thread_id = loaded.thread.thread_id
    after_start = await world.threads.runner.load(thread_id)
    started = after_start.view.open_human_step
    assert started is not None
    assert started.step_key == "edit"
    listed = await world.threads.reads.list_threads(world.project_id, reader=world.host, limit=50)
    assert [line.edited_item for line in listed if line.thread_id == str(thread_id)] == [edited]

    request = next(entry for entry in after_start.path if entry.number == started.request_entry)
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

    # A fork at the edit request, keeping the Workflow, edits the same item (Sol R2-2).
    fork = await world.threads.starts.fork(
        thread_id,
        project_id=world.project_id,
        at_entry=request.number,
        title="A fictional fork of the edit",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="edit-fork",
    )
    listed = await world.threads.reads.list_threads(world.project_id, reader=world.host, limit=50)
    forked = str(fork.thread.thread_id)
    assert [line.edited_item for line in listed if line.thread_id == forked] == [edited]
    # Workflow lists offer the Workflow as recently used (F123): a fork and a free Thread
    # started after it start none, so they never hide it (Sol F123 grouping S2).
    await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional free Thread",
        workflow=None,
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="free-after-edit",
    )
    edit_workflow = VersionRef.parse(pipeline).item_id
    other = ItemId.generate()
    recent = await world.threads.reads.recent_workflows(
        world.project_id, frozenset({edit_workflow, other}), reader=world.host, limit=3
    )
    assert recent == [edit_workflow]
    # Only the items a list could show are answered (Sol F123 grouping S4): a starred one,
    # left out of the question, never takes a place.
    assert (
        await world.threads.reads.recent_workflows(
            world.project_id, frozenset({other}), reader=world.host, limit=3
        )
        == []
    )


async def test_an_edit_within_a_workflow_version_names_both_and_starts(world: World) -> None:
    """Spec: ADR-0037 D7 (PK-12): an edit made as a Run's Workflow runs the item names that
    Workflow version after the item, and the Thread starts on the item and is filed under
    the whole text, which the web app reads back."""
    proposal = Proposal(world)
    pipeline = await _edit_pipeline(proposal)
    edited = await proposal.add(
        PromptContent(kind="prompt", name="Fictional prompt", text="Describe the register.")
    )
    version = await proposal.merge()
    within = f"{edited} within {pipeline}"
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Edit a fictional prompt within its Workflow",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="edit-within-start",
        input_values={"item": within},
    )
    started = (await world.threads.runner.load(loaded.thread.thread_id)).view.open_human_step
    assert started is not None
    assert started.step_key == "edit"
    listed = await world.threads.reads.list_threads(world.project_id, reader=world.host, limit=50)
    thread_id = str(loaded.thread.thread_id)
    assert [line.edited_item for line in listed if line.thread_id == thread_id] == [within]
