"""`builtin:save_annotations@1` in a Run (G2): after the agent annotates into the Thread log
(`destination: thread_log`) and a person confirms the marks, the save step records its
`change_set` part, the change set that holds the reviewed set as its `dmw-annotation-set/1`
artifact, so a later review and merge step can bind it. The save step's change set is the only
one: the annotate step raises no background proposal, and nothing goes to module D. The real
path over a disposable MongoDB with a fake connector. Fictional entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.turn_entries import AnnotationSet, ChangeSetResult, StepOutputPayload
from tests.threads.batch_support import (
    REVIEW_OUTPUT_STEP,
    annotate_and_finish,
    settle,
    started_turns,
)
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, tool_step, use, workflow
from tests.threads.waiting import wait_for_item

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.refs import CollectionVersionRef
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

SAVE_STEP_INPUTS: dict[str, JsonValue] = {
    "inputs": {"annotations": {"source": "input", "input": "annotations"}},
    "input_slots": {"annotations": {"accepts": ["annotations"], "required": True}},
}


async def _workflow(world: World) -> tuple[VersionRef, CollectionVersionRef]:
    """annotate (agent) → review (a person confirms the marks) → save."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    annotate = await proposal.add(
        annotation_step(prompt, labels.split("@")[0], required=True, destination="thread_log")
    )
    review = await proposal.add(REVIEW_OUTPUT_STEP)
    save = await proposal.add(
        tool_step("builtin:save_annotations@1", name="Save the annotations", **SAVE_STEP_INPUTS)
    )
    pipeline = await proposal.add(
        workflow(
            [
                use("annotate", annotate),
                use("review", review, {"annotations": {"from_step": "annotate", "part": "result"}}),
                use("save", save, {"annotations": {"from_step": "review", "part": "result"}}),
            ]
        )
    )
    return VersionRef.parse(pipeline), await proposal.merge()


async def test_the_save_step_records_the_change_set_holding_the_reviewed_set(
    world: World,
) -> None:
    pipeline, version = await _workflow(world)
    async with connected(world) as socket:
        loaded = await world.threads.starts.start(
            project_id=world.project_id,
            title="Annotate and save a fictional entry",
            workflow=pipeline,
            bindings=world.bindings.model_copy(update={"content_version": str(version)}),
            settings=world.settings(),
            actor=world.host,
            client_key="save",
        )
        thread_id = loaded.thread.thread_id
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        (start,) = started_turns(socket)
        await annotate_and_finish(world, socket, start, place="Nirgendwo")
        await settle(world, socket)

        loaded = await world.threads.runner.load(thread_id)
        assert loaded.view.open_human_step is not None
        number = loaded.view.open_human_step.request_entry
        request = next(entry.payload for entry in loaded.path if entry.number == number)
        assert isinstance(request, HumanStepRequestedPayload)
        reviewed = request.reviewed_input()
        assert reviewed is not None
        assert isinstance(reviewed.value, AnnotationSet)
        await world.threads.conversation.record_human_input(
            thread_id,
            answers_entry=number,
            comment=None,
            choice=None,
            result=reviewed.value,
            client_key="review",
            actor=world.host,
        )
        saved = await wait_for_item(
            lambda: world.threads.reads.entries(thread_id, after=0, limit=200),
            lambda entry: (
                isinstance(entry.payload, StepOutputPayload) and entry.payload.part == "change_set"
            ),
            "the save step's change_set part",
        )
        await settle(world, socket)

    assert isinstance(saved.payload, StepOutputPayload)
    result = saved.payload.output
    assert isinstance(result, ChangeSetResult), "a review or merge step binds this part"
    view = await world.content.project_change_sets.change_set_view(
        ChangeSetId.parse(result.change_set_id)
    )
    assert str(view.diff.head) == result.head
    assert view.record.title.endswith("from step save")
    (artifact,) = (item for item in view.diff.items if item.kind.value == "artifact")
    assert artifact.new is not None
    content = (await world.content.process_items.open_artifact(artifact.new)).content
    assert isinstance(content, dict)
    marks = content["annotations"]
    assert isinstance(marks, list)
    assert [(mark["quote"], mark["label"]) for mark in marks if isinstance(mark, dict)] == [
        ("Nirgendwo", "place")
    ]
    assert content["label_list"] == reviewed.value.label_list

    listed = await world.content.project_change_sets.list_change_sets(
        world.project_id, state=None, limit=50
    )
    assert [record.title for record in listed if "from step" in record.title] == [
        view.record.title
    ], "the annotate step proposes nothing in the background"
    assert world.knowledge.recorded == [], "neither the set nor its review is knowledge data"
