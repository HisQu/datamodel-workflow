"""Spec: threads.md, As built: fork continuation and reruns (D6, engine audit E-02). Through
the real fork service over a disposable MongoDB: a fork onto a new corpus version re-binds
the subject to the document's version there and keeps the earlier entries; a fork onto a
new Workflow version keeps the progress of the unchanged step, reruns the changed one and
completes. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import HumanStepDefinition, StepContent, TextResponse
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.entries import ForkOriginPayload, RetainedStep
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.protocol.turns import TurnKind
from tests.content.fictional_corpora import REGISTER_RECORDS
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _human_step(name: str) -> StepContent:
    return StepContent(
        kind="step",
        definition=HumanStepDefinition(
            kind="human",
            name=name,
            description="A participant answers about the fictional register.",
            instructions=f"{name} for Valdoria's register.",
            inputs={},
            response=TextResponse(kind="text"),
        ),
    )


DESCRIBE: Final = _human_step("Describe the entry")
CONFIRM: Final = _human_step("Confirm the description")


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _answer(world: World, thread: LoadedThread, key: str) -> None:
    view = (await world.threads.runner.load(thread.thread.thread_id)).view
    assert view.open_human_step is not None
    await world.threads.conversation.record_human_input(
        thread.thread.thread_id,
        answers_entry=view.open_human_step.request_entry,
        comment="Marked as described.",
        choice=None,
        result=None,
        client_key=key,
        actor=world.host,
    )


async def _completed(world: World) -> tuple[LoadedThread, str, str, str]:
    """A Thread whose two human steps are answered: its Workflow is completed. Also the
    Workflow and its two steps."""
    proposal = Proposal(world)
    describe = await proposal.add(DESCRIBE)
    confirm = await proposal.add(CONFIRM)
    pipeline = await proposal.add(workflow([use("describe", describe), use("confirm", confirm)]))
    version = await proposal.merge()
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="Describe a fictional entry",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    await _answer(world, started, "describe")
    await _answer(world, started, "confirm")
    loaded = await world.threads.runner.load(started.thread.thread_id)
    assert loaded.view.workflow_completed
    return loaded, pipeline, describe, confirm


async def test_a_fork_onto_a_new_corpus_version_rebinds_the_subject_and_keeps_the_entries(
    world: World,
) -> None:
    parent, *_ = await _completed(world)
    corpus = CollectionVersionRef.parse(str(parent.view.bindings.corpus_version))
    changed = REGISTER_RECORDS[0].model_copy(update={"text": "Ada Erfunden, a fictional nun."})
    newer = await world.content.corpora.import_documents(
        corpus_id=corpus.collection_id,
        request=CorpusImportRequest(records=(changed,), mode=ImportMode.UPSERT, segmentation=None),
        expected_version=None,
        actor=world.host,
    )
    at_entry = parent.view.last_number

    fork = await world.threads.starts.fork(
        parent.thread.thread_id,
        project_id=world.project_id,
        at_entry=at_entry,
        title="The same entry, newer text",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="fork-corpus",
        corpus_version=newer.version,
    )

    moved = (
        await world.content.corpora.open_document_in_version(newer.version, world.document.item_id)
    ).reference
    assert moved != world.document
    assert fork.view.bindings.corpus_version == str(newer.version)
    assert fork.view.bindings.subject == str(moved)
    assert [entry.model_dump() for entry in fork.path[:at_entry]] == [
        entry.model_dump() for entry in parent.path
    ], "the earlier entries are the parent's, unchanged"
    states = {key: progress.state for key, progress in fork.view.step_progress.items()}
    assert states == {"describe": StepProgressState.DUE, "confirm": StepProgressState.NOT_DUE}
    assert not fork.view.workflow_completed


async def test_a_corpus_version_without_the_document_is_refused(world: World) -> None:
    parent, *_ = await _completed(world)
    corpus = CollectionVersionRef.parse(str(parent.view.bindings.corpus_version))
    without = await world.content.corpora.import_documents(
        corpus_id=corpus.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS[1:2], mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=world.host,
    )

    with pytest.raises(DmwError) as refused:
        await world.threads.starts.fork(
            parent.thread.thread_id,
            project_id=world.project_id,
            at_entry=parent.view.last_number,
            title="An entry that is gone",
            bindings=None,
            workflow=None,
            continue_with_step=None,
            actor=world.host,
            client_key="fork-gone",
            corpus_version=without.version,
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == "bindings.subject"


async def test_a_fork_onto_a_new_workflow_version_keeps_the_unchanged_step(world: World) -> None:
    parent, pipeline, describe, confirm = await _completed(world)
    proposal = Proposal(world)
    reworded = await proposal.replace(
        VersionRef.parse(confirm).item_id, _human_step("Confirm the description twice")
    )
    newer = await proposal.replace(
        VersionRef.parse(pipeline).item_id,
        workflow([use("describe", describe), use("confirm", reworded)]),
    )
    version = await proposal.merge()

    fork = await world.threads.starts.fork(
        parent.thread.thread_id,
        project_id=world.project_id,
        at_entry=parent.view.last_number,
        title="The reworded confirmation",
        bindings=parent.view.bindings.model_copy(update={"content_version": str(version)}),
        workflow=VersionRef.parse(newer),
        continue_with_step=None,
        actor=world.host,
        client_key="fork-workflow",
    )

    origin = fork.path[parent.view.last_number].payload
    assert isinstance(origin, ForkOriginPayload)
    assert origin.retained_steps == (
        RetainedStep(step_key="describe", state=StepProgressState.DONE),
    )
    assert origin.continue_with_step == "confirm"
    states = {key: progress.state for key, progress in fork.view.step_progress.items()}
    assert states == {"describe": StepProgressState.DONE, "confirm": StepProgressState.DUE}

    await world.threads.conversation.request_turn(
        fork.thread.thread_id,
        turn_kind=TurnKind.STEP,
        step_key="confirm",
        step=None,
        input_entries={},
        client_key="confirm",
        actor=world.host,
    )
    await _answer(world, fork, "confirm-again")
    done = await world.threads.runner.load(fork.thread.thread_id)
    assert done.view.workflow_completed, "the kept step and the rerun one complete the fork"
