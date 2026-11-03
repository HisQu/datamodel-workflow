"""Spec: W-22 (the product lead's brief, 30 Oct: projection order; the map's witness X15). A
Thread's status names the entry its folded facts reflect and a server revision that moves with
every append, projection and change the log does not show, so a reader keeps the newest. A
record an older shape projected is written again at startup. Fictional texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import StepContent, TypeRef, ValueKind, WorkflowInputDeclaration
from dmw.kernel.events import EventBus
from dmw.kernel.refs import VersionRef
from dmw.threads import thread_facts
from dmw.threads.domain.answering import request_audience
from dmw.threads.domain.workflow_outcome import NOT_DECLARED
from dmw.threads.events import publish_state_changed
from dmw.threads.persistence.thread_projection import PROJECTION_VERSION
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from dmw.threads.services.thread_log.log import ThreadLog
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.services.thread_log.test_thread_log import _free_thread, _message

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads import ThreadListing
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_FIELDS_BEFORE_W22 = (
    "revision",
    "projection_version",
    "workflow_active",
    "workflow_completed",
    "open_turn_step_key",
    "open_human_step_key",
    "current_step",
    "workflow_result",
)
"""What `StoredThread` gained with W-22: a record written at `9046de1fd` has none of them."""


async def _line(world: World, thread_id: ThreadId) -> ThreadListing:
    listed = await world.threads.reads.listing(thread_id)
    assert listed is not None
    return listed


async def test_the_revision_moves_with_appends_projections_and_runtime_changes(
    world: World,
) -> None:
    """X15: the newest entry runs ahead of the folded facts until the projection is written,
    and an approval or presence change moves no entry number."""
    loaded = await _free_thread(world)
    thread_id = loaded.thread.thread_id
    first = await _line(world, thread_id)

    # Appended, not yet projected: the line says which entry its status reflects.
    log = ThreadLog(world.threads.storage, events=EventBus(), now=world.clock.now, retry_limit=5)
    await log.append(loaded.thread, _message(world, "A fictional note.", "note"), expected_last=1)
    appended = await _line(world, thread_id)
    assert (appended.last_entry_number, appended.projection.through_entry) == (2, 1)

    await world.threads.runner.refresh(thread_id)
    projected = await _line(world, thread_id)
    assert projected.projection.through_entry == 2

    await publish_state_changed(world.events, world.threads.storage.threads, thread_id)
    changed = await _line(world, thread_id)
    overview = thread_facts(await world.threads.reads.overview(thread_id)).projection

    revisions = [line.projection.revision for line in (first, appended, projected, changed)]
    assert revisions == sorted(set(revisions)), "each change is newer than the one before"
    assert changed.last_entry_number == projected.last_entry_number, "no entry moved"
    assert overview.revision == changed.projection.revision, "list and overview read one order"


async def test_startup_writes_records_of_the_older_shape_again(world: World) -> None:
    """The server database is permanent: a record from before W-22 reads as it is, and
    `recover` writes its status in the current shape, so the list line matches the overview."""
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional Workflow run",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="older-shape",
    )
    thread_id = started.thread.thread_id
    current = await _line(world, thread_id)
    assert current.projection.current_step is not None
    collection = world.connection.document_collection(THREADS_COLLECTION_NAME)
    await collection.update_one(
        {"_id": thread_id.value}, {"$unset": dict.fromkeys(_FIELDS_BEFORE_W22, "")}
    )

    older = await _line(world, thread_id)
    assert older.projection.workflow is not None
    assert not older.projection.workflow.active, "until recovery, the new fields' defaults"
    assert older.projection.current_step is None

    restarted = world.restarted()
    await restarted.recover()

    record = await restarted.storage.threads.find(thread_id)
    assert record is not None
    stored = await collection.find_one({"_id": thread_id.value})
    assert stored is not None
    assert stored["projection_version"] == PROJECTION_VERSION
    upgraded = await restarted.reads.listing(thread_id)
    assert upgraded is not None
    assert upgraded.projection.workflow == current.projection.workflow
    assert upgraded.projection.current_step == current.projection.current_step
    assert upgraded.projection.display_status is current.projection.display_status
    assert upgraded.projection.revision > older.projection.revision
    overview = thread_facts(await restarted.reads.overview(thread_id)).projection
    assert upgraded.projection == overview


async def test_startup_adds_the_completion_entry_and_outcome_to_w22s_first_shape(
    world: World,
) -> None:
    """A record W-22's first landing wrote (version 1) has no completion entry and no
    outcome; it reads with their defaults, and `recover` writes them."""
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional Workflow run",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="first-w22-shape",
    )
    thread_id = started.thread.thread_id
    current = await _line(world, thread_id)
    collection = world.connection.document_collection(THREADS_COLLECTION_NAME)
    await collection.update_one(
        {"_id": thread_id.value},
        {"$unset": {"workflow_result": ""}, "$set": {"projection_version": 1}},
    )
    older = await _line(world, thread_id)
    assert older.projection.workflow is not None
    assert older.projection.workflow.outcome == NOT_DECLARED
    assert older.projection.workflow.completed_entry is None

    restarted = world.restarted()
    await restarted.recover()

    stored = await collection.find_one({"_id": thread_id.value})
    assert stored is not None
    assert stored["projection_version"] == PROJECTION_VERSION
    assert stored["workflow_result"] is not None
    upgraded = await restarted.reads.listing(thread_id)
    assert upgraded is not None
    assert upgraded.projection.workflow == current.projection.workflow
    assert upgraded.projection == thread_facts(await restarted.reads.overview(thread_id)).projection


async def _merged_steps(world: World) -> tuple[str, str, str]:
    """A Workflow whose person step asks at once, one whose step needs a note a person gives
    first (exposed, so it is valid unwired), and the content version they are in."""
    proposal = Proposal(world)
    ask = await proposal.add(_person_step("Describe the change", {}))
    review = await proposal.add(
        _person_step("Review the note", {"note": {"accepts": ["text"], "required": True}})
    )
    asking = await proposal.add(workflow([use("describe", ask)]))
    needing = await proposal.add(
        workflow([use("review", review)]).model_copy(
            update={
                "declared_inputs": (
                    WorkflowInputDeclaration(
                        name="note",
                        accepts=(TypeRef.of_stored(ValueKind.TEXT),),
                        required=True,
                        label="Note",
                        description="",
                        destination="review.note",
                    ),
                )
            }
        )
    )
    return asking, needing, str(await proposal.merge())


def _person_step(name: str, inputs: dict[str, object]) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": name,
                "description": "",
                "instructions": "Write a few fictional words.",
                "inputs": inputs,
                "response": {"kind": "text"},
            },
        }
    )


async def test_startup_writes_the_waiting_requests_audience_into_shape_3_and_counts_it(
    processes_world: World, caplog: pytest.LogCaptureFixture
) -> None:
    """W-22 landing 3 slice 1: a record of shape 2 has no response kind for its open request and
    no missing inputs for its current step, so its list line shows no waiting request and a step
    with nothing missing; `recover` writes them, and logs how many records it wrote, which is
    how many were of an older shape."""
    world = processes_world
    asking, needing, version = await _merged_steps(world)
    runs: dict[str, ThreadId] = {}
    for key, reference in (("asking", asking), ("needing", needing)):
        started = await world.threads.starts.start(
            project_id=world.project_id,
            title=f"A fictional run, {key}",
            workflow=VersionRef.parse(reference),
            bindings=world.bindings.model_copy(update={"content_version": version}),
            settings=world.settings(),
            actor=world.host,
            client_key=key,
        )
        runs[key] = started.thread.thread_id
    asking_line = await _line(world, runs["asking"])
    waiting = asking_line.projection.open_human_step
    assert waiting is not None
    assert waiting.response_kind == "text"
    assert waiting.audience is request_audience("text", asking_line.state)
    needs = (await _line(world, runs["needing"])).projection.current_step
    assert needs is not None
    assert needs.missing_inputs == ["note"]
    collection = world.connection.document_collection(THREADS_COLLECTION_NAME)
    await collection.update_many(
        {"_id": {"$in": [thread_id.value for thread_id in runs.values()]}},
        {
            "$unset": {"open_human_step_response_kind": "", "current_step.missing_inputs": ""},
            "$set": {"projection_version": 2},
        },
    )
    assert (await _line(world, runs["asking"])).projection.open_human_step is None
    older_step = (await _line(world, runs["needing"])).projection.current_step
    assert older_step is not None
    assert older_step.missing_inputs == []
    older = await collection.count({"projection_version": {"$not": {"$gte": PROJECTION_VERSION}}})

    restarted = world.restarted()
    with caplog.at_level("INFO", logger="dmw.threads.module.facade"):
        await restarted.recover()

    for thread_id in runs.values():
        stored = await collection.find_one({"_id": thread_id.value})
        assert stored is not None
        assert stored["projection_version"] == PROJECTION_VERSION
    asked = await restarted.reads.listing(runs["asking"])
    assert asked is not None
    assert asked.projection.open_human_step == waiting
    needed = await restarted.reads.listing(runs["needing"])
    assert needed is not None
    assert needed.projection.current_step == needs
    assert f"{older} Threads written in shape {PROJECTION_VERSION}" in caplog.messages


async def test_startup_writes_a_shape_3_record_again_with_module_bs_missing_inputs(
    processes_world: World,
) -> None:
    """WD-1+3 S1b: from shape 4, a step's missing inputs are module B's plan with what has run.
    W-22 landing 3's code wrote shape 3 with the old rule, which kept an input that was already
    filled in some cases (F-1: a fork point's result; D-5: a wire that gave nothing). A record of
    shape 3 is written again at startup with the planned inputs."""
    world = processes_world
    _asking, needing, version = await _merged_steps(world)
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional run, needing",
        workflow=VersionRef.parse(needing),
        bindings=world.bindings.model_copy(update={"content_version": version}),
        settings=world.settings(),
        actor=world.host,
        client_key="needing-shape-3",
    )
    thread_id = started.thread.thread_id
    needs = (await _line(world, thread_id)).projection.current_step
    assert needs is not None
    assert needs.missing_inputs == ["note"]
    collection = world.connection.document_collection(THREADS_COLLECTION_NAME)
    # Shape 3 as the old rule wrote it: landing 3's fields, with an input B's plan finds filled.
    await collection.update_many(
        {"_id": thread_id.value},
        {
            "$set": {
                "projection_version": 3,
                "current_step.missing_inputs": ["instance_data", "note"],
            }
        },
    )
    stale = (await _line(world, thread_id)).projection.current_step
    assert stale is not None
    assert stale.missing_inputs == ["instance_data", "note"]

    restarted = world.restarted()
    await restarted.recover()

    stored = await collection.find_one({"_id": thread_id.value})
    assert stored is not None
    # Written in the current shape, which keeps shape 4's planned inputs (shape 5 adds a field).
    assert stored["projection_version"] == PROJECTION_VERSION >= 4
    rewritten = await restarted.reads.listing(thread_id)
    assert rewritten is not None
    assert rewritten.projection.current_step == needs
