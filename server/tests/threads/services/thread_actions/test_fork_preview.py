"""Spec: threads.md, As built: fork continuation and reruns, the fork preview and notes on
kept steps (D37; Johannes, 26 Oct evening). A fork onto a newer model keeps the annotation
step's result and notes that it was made with the older label list; the preview shows the
same steps, states, next step and notes as the fork it previews, also onto a changed
Workflow version, and writes nothing. Through the real services over a disposable MongoDB
with a fake connector; fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import AccessAction, Action
from dmw.api.routes.threads.bodies import ThreadBody
from dmw.api.routes.threads.fork_bodies import ForkPreviewBody
from dmw.kernel.refs import VersionRef
from dmw.threads import ForkRequest, ThreadViewer
from dmw.threads.domain.entries import ForkOriginPayload, KeptInputChange
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from tests.threads.batch_support import (
    annotate_and_finish,
    content_annotation_workflow,
    settle,
    started_turns,
)
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.services.mcp_calls.test_superseded_review import _confirm
from tests.threads.services.thread_actions.test_fork_onto_new_versions import (
    _completed,
    _human_step,
)

if TYPE_CHECKING:
    from dmw.threads import ForkPreview, LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _origin(fork: LoadedThread) -> ForkOriginPayload:
    origin = fork.path[fork.thread.first_own_number - 1].payload
    assert isinstance(origin, ForkOriginPayload)
    return origin


def _assert_previewed(preview: ForkPreview, fork: LoadedThread) -> None:
    """The preview folds the very entry the fork appended, and names each step by the
    version the fork's Workflow runs under its key (R3-02)."""
    outline = preview.plan.outline
    assert outline is not None
    assert [
        (step.step_key, step.step)
        for step in ForkPreviewBody.of(preview, AccessAction(action=Action.PROPOSE_CHANGE)).steps
    ] == [(step.key, str(step.step)) for step in outline.steps]
    states = {key: progress.state for key, progress in fork.view.step_progress.items()}
    assert {key: progress.state for key, progress in preview.view.step_progress.items()} == states
    assert preview.plan.origin(title="x", by=preview.plan.point.source.thread.created_by) == (
        _origin(fork).model_copy(update={"title": "x"})
    )


async def _reviewed(world: World) -> tuple[LoadedThread, str]:
    """A Thread whose annotation step ran and whose review was confirmed; the label list
    version the annotation step read."""
    pipeline, version = await content_annotation_workflow(world, review_output=True)
    async with connected(world) as socket:
        started = await world.threads.starts.start(
            project_id=world.project_id,
            title="Annotate a fictional entry",
            workflow=pipeline,
            bindings=world.bindings.model_copy(update={"content_version": str(version)}),
            settings=world.settings(),
            actor=world.host,
            client_key="start",
        )
        thread_id = started.thread.thread_id
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        await annotate_and_finish(world, socket, started_turns(socket)[0], place="Nirgendwo")
        await settle(world, socket)
        waiting = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert waiting is not None
        await _confirm(world, thread_id, waiting.request_entry, "review")
        await settle(world, socket)
    parent = await world.threads.runner.load(thread_id)
    request = next(
        entry.payload for entry in parent.path if isinstance(entry.payload, TurnRequestedPayload)
    )
    (labels_read,) = next(
        use.references_read
        for use in request.versions_used.placeholders
        if use.placeholder == "labels"
    )
    return parent, labels_read


async def _forked_onto(world: World, parent: LoadedThread, newer: object, key: str) -> LoadedThread:
    return await world.threads.starts.fork(
        parent.thread.thread_id,
        at_entry=parent.view.last_number,
        title="On a newer model",
        bindings=parent.view.bindings.model_copy(update={"content_version": str(newer)}),
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key=key,
    )


async def test_a_kept_step_notes_the_label_list_the_fork_binds_anew(world: World) -> None:
    parent, labels_read = await _reviewed(world)
    thread_id = parent.thread.thread_id
    old_labels = VersionRef.parse(labels_read)
    proposal = Proposal(world)
    new_labels = await proposal.replace(
        old_labels.item_id, LABELS.model_copy(update={"name": "Fictional register labels, revised"})
    )
    newer = await proposal.merge()
    asked = ForkRequest(
        at_entry=parent.view.last_number,
        bindings=parent.view.bindings.model_copy(update={"content_version": str(newer)}),
        workflow=None,
        continue_with_step=None,
    )

    preview = await world.threads.starts.preview_fork(thread_id, asked, world.host)
    assert (await world.threads.runner.load(thread_id)).view.last_number == asked.at_entry, (
        "the preview writes nothing"
    )
    fork = await world.threads.starts.fork(
        thread_id,
        at_entry=asked.at_entry,
        title="On the revised labels",
        bindings=asked.bindings,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="fork",
    )

    assert _origin(fork).kept_input_changes == (
        KeptInputChange(step_key="annotate", input="labels", read=labels_read, now=new_labels),
    ), "the review is a human step: it read nothing to note"
    assert fork.view.step_progress["annotate"].state.value == "done", "nothing reruns by itself"
    shown = ThreadBody.of(await world.threads.reads.overview(fork.thread.thread_id), ThreadViewer())
    assert shown.facts.kept_input_changes == list(_origin(fork).kept_input_changes), (
        "the Thread shows the note on its kept step (R3-03)"
    )
    _assert_previewed(preview, fork)


async def test_no_note_when_the_model_moved_but_what_the_step_read_did_not(world: World) -> None:
    """A newer content version alone is no note: the kept step's label list is the same
    version in it."""
    parent, _ = await _reviewed(world)
    proposal = Proposal(world)
    await proposal.add(ANNOTATION_PROMPT.model_copy(update={"name": "An unrelated prompt"}))
    newer = await proposal.merge()
    assert str(newer) != parent.view.bindings.content_version

    fork = await _forked_onto(world, parent, newer, "fork-unrelated")

    assert _origin(fork).kept_input_changes == ()


async def test_the_preview_of_a_fork_onto_a_changed_workflow_is_that_fork(world: World) -> None:
    parent, pipeline, describe, confirm = await _completed(world)
    proposal = Proposal(world)
    reworded = await proposal.replace(
        VersionRef.parse(confirm).item_id, _human_step("Confirm the description again")
    )
    newer = await proposal.replace(
        VersionRef.parse(pipeline).item_id,
        workflow([use("describe", describe), use("confirm", reworded)]),
    )
    version = await proposal.merge()
    asked = ForkRequest(
        at_entry=parent.view.last_number,
        bindings=parent.view.bindings.model_copy(update={"content_version": str(version)}),
        workflow=VersionRef.parse(newer),
        continue_with_step=None,
    )

    preview = await world.threads.starts.preview_fork(parent.thread.thread_id, asked, world.host)
    fork = await world.threads.starts.fork(
        parent.thread.thread_id,
        at_entry=asked.at_entry,
        title="The reworded confirmation",
        bindings=asked.bindings,
        workflow=asked.workflow,
        continue_with_step=None,
        actor=world.host,
        client_key="fork-workflow",
    )

    assert {key: p.state.value for key, p in preview.view.step_progress.items()} == {
        "describe": "done",
        "confirm": "due",
    }
    _assert_previewed(preview, fork)
