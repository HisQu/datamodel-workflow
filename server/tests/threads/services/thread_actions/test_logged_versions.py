"""Spec: threads.md, "A version a log names": what a Run's log names is asked of the Run's
project before it is opened, in a save as Workflow (reviews.md R-8), a fork and its preview
(T-10), a page of entries (T-1b) and an import. A version of another project, one of a library
the project no longer pins and one that never was get one answer, in both forms a Git object ID
has; a Run of the project's own loses nothing. Real services, fictional data only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import StepStart
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId, ProjectId
from dmw.threads import ForkRequest, RecordedThread, WorkflowPick
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.services.thread_actions import imports
from dmw.threads.services.turns.outlines import OutlineReader
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged
from tests.threads.services.thread_actions.test_thread_import import (
    DESCRIBE_STEP,
    _finished_thread,
    _library_run,
    _recording,
    _request,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Iterable

    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

UNUSED: Final = ("1" * 40, "1" * 64)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _each_form(references: Iterable[str]) -> list[str]:
    """Each version, then its ID at versions of both forms nothing has."""
    return [
        text
        for reference in references
        for text in (reference, *(f"{reference.partition('@')[0]}@{end}" for end in UNUSED))
    ]


async def _unpin(world: World) -> None:
    """The project pins no library any more."""
    content = world.content
    latest = await content.project_content.latest_version(world.project_id)
    pinned = await content.project_libraries.bindings(latest)
    assert pinned is not None
    none = ReplaceItem(pinned.reference.item_id, bindings_artifact(ModuleKind.PROJECT))
    await merged(content, world.project_id, [none])


async def _not_the_projects(world: World) -> list[str]:
    """Item versions the project may not name: another project's step and document, a step of a
    library it no longer pins, and one that never was."""
    content, other = world.content, ProjectId.generate()
    view = await merged(content, other, [CreateItem(DESCRIBE_STEP)])
    corpus = await content.corpora.create_corpus(
        project_id=other, name="Another", segmentation=REGISTER_SEGMENTATION, actor=AUTHOR
    )
    filled = await content.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS[:1], mode=ImportMode.UPSERT, segmentation=None
        ),
        expected_version=None,
        actor=AUTHOR,
    )
    document = await content.corpora.open_document_in_version(
        filled.version, filled.added_item_ids[0]
    )
    _, unpinned = await _library_run(world)
    await _unpin(world)
    step = new_reference(view, ProjectItemKind.STEP, DESCRIBE_STEP.definition.name)
    never = f"{ItemId.generate()}@{UNUSED[0]}"
    return _each_form([step, str(document.reference), unpinned, never])


async def _logged(
    world: World, recorded: LoadedThread, recording: RecordedThread, patch: pytest.MonkeyPatch
) -> LoadedThread:
    """A Run whose log is the recording's, whatever versions it names."""
    with patch.context() as unasked:
        unasked.setattr(imports, "version_references", lambda _entries: frozenset())
        return await world.threads.imports.import_recording(_request(world, recorded, recording))


async def _refusal(answer: Awaitable[object], named: str) -> tuple[object, ...]:
    """The whole refusal, the version the log itself names written as NAMED."""
    with pytest.raises(DmwError) as refused:
        await answer
    error = refused.value
    return error.code, error.message, str(sorted(error.details.items())).replace(named, "NAMED")


def _naming(recording: RecordedThread, named: str, instead: str) -> RecordedThread:
    """The recording with `named` wherever it names `instead`."""
    text = recording.model_dump_json().replace(instead, named)
    return RecordedThread.model_validate_json(text)


def _requests(entries: Iterable[ThreadEntry]) -> list[HumanStepRequestedPayload]:
    return [e.payload for e in entries if isinstance(e.payload, HumanStepRequestedPayload)]


async def test_a_step_the_log_names_is_asked_of_the_project_before_it_is_opened(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In a save, and in a page of entries, which serves the request as recorded."""
    named = await _not_the_projects(world)
    own = await _finished_thread(world, client_key="own")
    recording = await _recording(world, own)
    ran = _requests(own.path)[0].step

    async def save(run: LoadedThread) -> str:
        thread_id = run.thread.thread_id
        offer = await world.threads.workflow_saving.save_offer(thread_id)
        saved = await world.threads.workflow_saving.save_as_workflow(
            thread_id,
            saved_at=offer.saved_at,
            picks=[
                WorkflowPick(entry_number=entry.entry_number, key=None, start=StepStart.AUTOMATIC)
                for entry in offer.candidates
            ],
            name="Describe again",
            description="",
            actor=world.host,
        )
        return saved.steps[0].step

    answers: set[tuple[object, ...]] = set()
    served: list[object] = []
    for step in named:
        run = await _logged(world, own, _naming(recording, step, ran), monkeypatch)
        answers.add(await _refusal(save(run), step))
        page = await world.threads.reads.entries(run.thread.thread_id, after=0, limit=100)
        served += [request.translations for request in _requests(page)]

    ((code, _, details),) = answers
    assert code is ErrorCode.RESOURCE_NOT_FOUND
    assert details == "[('reference', 'NAMED'), ('resource_kind', 'version_reference')]"
    assert served == [None] * len(named)
    assert await save(own) == ran


async def test_a_content_version_the_log_names_is_the_projects_own_before_a_fork_reads_it(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An outline kept for one project's Run is no answer for another's either."""
    run, _ = await _library_run(world)
    content, starts = world.content, world.threads.starts
    libraries = await content.project_libraries.latest_library_versions(world.project_id)
    last = run.view.last_number
    asked = ForkRequest(at_entry=last, bindings=None, workflow=None, continue_with_step=None)
    before = await starts.preview_fork(world.project_id, run.thread.thread_id, asked, world.host)
    await _unpin(world)
    other = ProjectId.generate()
    await merged(content, other, [CreateItem(DESCRIBE_STEP)])
    named = _each_form(
        [
            str(await content.project_content.latest_version(other)),
            str(libraries[0].version),
            f"{CollectionId.generate()}@{UNUSED[0]}",
        ]
    )
    recording = await _recording(world, run)
    first, end = recording.entries[0], recording.entries[-1]
    bindings = first.payload["bindings"]
    assert isinstance(bindings, dict)

    def bound(number: int, version: JsonValue) -> object:
        at = {"content_version": version}
        changed = {"settings": first.payload["settings"], "bindings": bindings | at}
        payload = {"kind": "settings_changed", "previous_entry": number - 1, **changed}
        return end.model_copy(update={"number": number, "payload": payload})

    answers: set[tuple[object, ...]] = set()
    for version in named:
        changes = (bound(last + 1, version), bound(last + 2, bindings["content_version"]))
        rebound = recording.model_copy(update={"entries": (*recording.entries, *changes)})
        logged = (await _logged(world, run, rebound, monkeypatch)).thread.thread_id
        there = replace(asked, at_entry=last + 1)
        preview = starts.preview_fork(world.project_id, logged, there, world.host)
        answers.add(await _refusal(starts.fork_point(logged, last + 1), version))
        answers.add(await _refusal(preview, version))

    outlines = OutlineReader(content)
    assert await outlines.path_outline(run.path) == before.plan.outline
    started = run.path[0].payload.model_copy(update={"project_id": str(other)})
    elsewhere = run.path[0].model_copy(update={"payload": started})
    answers.add(await _refusal(outlines.path_outline([elsewhere]), str(bindings)))
    ((code, _, details),) = answers
    assert code is ErrorCode.INVALID_VALUE
    assert details == (
        "[('field', 'bindings.content_version'), ('rule', \"is not this project's content\")]"
    )
    again = await world.restarted().starts.preview_fork(
        world.project_id, run.thread.thread_id, asked, world.host
    )
    assert (again.plan.outline, again.plan.bindings) == (before.plan.outline, before.plan.bindings)


async def test_an_import_stores_no_version_the_project_may_not_name(world: World) -> None:
    """In either form; a recorded content version, whose commit is the recording server's own,
    is mapped in either form."""
    named = await _not_the_projects(world)
    own = await _finished_thread(world, client_key="own")
    recording = await _recording(world, own)
    ran = _requests(own.path)[0].step
    named += _each_form([ran])[1:]
    ask = world.threads.imports.import_recording

    answers = {
        await _refusal(ask(_request(world, own, _naming(recording, version, ran))), version)
        for version in named
    }

    ((code, _, details),) = answers
    assert code is ErrorCode.INVALID_VALUE
    assert "('unresolved', ['NAMED'])" in str(details)
    bound = own.view.bindings.content_version
    for commit in UNUSED:
        elsewhere = _naming(recording, commit, bound.partition("@")[2])
        assert (await ask(_request(world, own, elsewhere))).view.bindings.content_version == bound
