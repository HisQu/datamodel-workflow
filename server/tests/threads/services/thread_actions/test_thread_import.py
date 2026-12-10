"""Thread import: a recorded Thread becomes a saved example run (threads.md T-1).

A recording imported into a project that holds its versions comes back entry for entry,
under a new Thread ID, marked as an imported example; importing it again returns the same
Thread. A recording that names a version the project lacks, a document whose text differs,
or a digest that does not match its value is refused before anything is written. A version
the recorded Workflow's reviewed definitions pin comes back as its run resolved it, even
when the project's pinned library version does not hold it. Item IDs are unique on a
server, so the round trip imports into the recording's own project. Fictional data only."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import HumanStepDefinition, StepContent, TextResponse, ValueKind
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import ImportedExample, RecordedThread, RecordingProvenance, ThreadImportRequest
from dmw.threads.domain.entries import ThreadEntry, user_author
from dmw.threads.domain.recording_mapping import entries_as_recorded, require_recorded_digests
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged
from tests.support import admit_any_pins
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

DESCRIBE_STEP: Final = StepContent(
    kind="step",
    definition=HumanStepDefinition(
        kind="human",
        name="Describe the change",
        description="A participant says what the fictional process should do.",
        instructions="Describe what Valdoria's register should mark.",
        inputs={},
        response=TextResponse(kind="text"),
    ),
)
PROVENANCE: Final = RecordingProvenance(
    recorded_at=datetime(2026, 10, 20, 9, 0, tzinfo=UTC),
    model="fictional-agent 1.0, model default",
    connector_version="0.1.0",
)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _finished_thread(
    world: World, library_workflow: str | None = None, *, client_key: str = "start"
) -> LoadedThread:
    """A finished one-step Thread: of this project's own Workflow, or of a library's. Each
    Thread a test starts takes its own `client_key`."""
    if library_workflow is None:
        proposal = Proposal(world)
        step = await proposal.add(DESCRIBE_STEP)
        pipeline = await proposal.add(workflow([use("describe", step)]))
        version = await proposal.merge()
    else:
        pipeline = library_workflow
        version = await world.content.project_content.latest_version(world.project_id)
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Describe a fictional change",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key=client_key,
    )
    view = (await world.threads.runner.load(loaded.thread.thread_id)).view
    assert view.open_human_step is not None
    await world.threads.conversation.record_human_input(
        loaded.thread.thread_id,
        answers_entry=view.open_human_step.request_entry,
        comment="Mark the offices of Valdoria.",
        choice=None,
        result=None,
        client_key="answer",
        actor=world.host,
    )
    return await world.threads.runner.load(loaded.thread.thread_id)


async def _recording(world: World, loaded: LoadedThread, **document: str) -> RecordedThread:
    """The Thread as `dmw-saved-run-export` records it."""
    content = CollectionVersionRef.parse(loaded.view.bindings.content_version)
    corpus = CollectionVersionRef.parse(str(loaded.view.bindings.corpus_version))
    opened = await world.content.corpora.open_document(world.document)
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=100)
    return RecordedThread.model_validate(
        {
            "format": "dmw-thread-recording/1",
            "title": loaded.view.title,
            "recorded": {
                "project_id": str(world.project_id),
                "thread_id": str(loaded.thread.thread_id),
                "user_ids": [str(world.host)],
                "content_collection_id": str(content.collection_id),
                "corpus_collection_id": str(corpus.collection_id),
            },
            "documents": [
                {
                    "key": opened.document.key,
                    "version": str(world.document),
                    "text_sha256": "sha256:"
                    + hashlib.sha256(opened.document.text.encode()).hexdigest(),
                }
                | document
            ],
            "change_set_ids": [],
            "entries": [entry.model_dump(mode="json", exclude={"thread_id"}) for entry in entries],
        }
    )


def _request(world: World, loaded: LoadedThread, recording: RecordedThread) -> ThreadImportRequest:
    return ThreadImportRequest(
        project_id=world.project_id,
        recording=recording,
        provenance=PROVENANCE,
        content_version=CollectionVersionRef.parse(loaded.view.bindings.content_version),
        corpus_version=CollectionVersionRef.parse(str(loaded.view.bindings.corpus_version)),
        documents={str(world.document): world.document},
        change_sets={},
        actor=world.host,
        call_line=lambda _tool, _arguments, _result: None,
    )


def _shape(entry: ThreadEntry) -> str:
    """The entry without the Thread it belongs to."""
    return entry.model_dump_json(exclude={"thread_id"}).replace(entry.thread_id, "THREAD")


async def test_a_recording_comes_back_entry_for_entry_as_a_marked_example(world: World) -> None:
    recorded = await _finished_thread(world)
    recording = await _recording(world, recorded)

    imported = await world.threads.imports.import_recording(_request(world, recorded, recording))
    again = await world.threads.imports.import_recording(_request(world, recorded, recording))

    assert imported.thread.thread_id != recorded.thread.thread_id
    assert again.thread.thread_id == imported.thread.thread_id
    assert [_shape(entry) for entry in imported.path] == [_shape(entry) for entry in recorded.path]
    assert [entry.at for entry in imported.path] == [entry.at for entry in recorded.path]
    assert imported.view.workflow_completed
    overview = await world.threads.reads.overview(imported.thread.thread_id)
    assert isinstance(overview.imported_example, ImportedExample)
    assert overview.imported_example.model == PROVENANCE.model
    assert (await world.threads.reads.overview(recorded.thread.thread_id)).imported_example is None


async def _library_run(world: World, description: str = "") -> tuple[LoadedThread, str]:
    """A finished run of a library Workflow whose step was merged into the library only
    after this project pinned the library (so outside the pinned history), and the step."""
    content = world.content
    library = ProjectId.generate()
    draft = await content.project_change_sets.propose_change_set(
        project_id=library,
        title="Fictional step",
        edits=[CreateItem(DESCRIBE_STEP)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    step = new_reference(draft, ProjectItemKind.STEP, "Describe the change")
    pipeline = workflow([use("describe", step)]).model_copy(update={"description": description})
    view = await merged(
        content, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY)), CreateItem(pipeline)]
    )
    flow = new_reference(view, ProjectItemKind.WORKFLOW, pipeline.name)
    pinned = await content.project_content.latest_version(library)
    pin = bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(pinned)})
    await merged(content, world.project_id, [CreateItem(pin)])
    await content.change_sets.merge_change_set(
        draft.record.change_set_id, reviewed_head=draft.diff.head, actor=AUTHOR, reason="Later."
    )
    with pytest.raises(DmwError):
        await content.collection_versions.require_in_project(
            world.project_id, VersionRef.parse(step)
        )
    return await _finished_thread(world, flow), step


def _started_with(recording: RecordedThread, **changes: JsonValue) -> RecordedThread:
    """The recording with fields of its `thread_started` payload replaced."""
    first, *rest = recording.entries
    return recording.model_copy(
        update={"entries": (first.model_copy(update={"payload": first.payload | changes}), *rest)}
    )


async def test_a_library_workflow_imports_with_the_versions_its_definition_pins(
    world: World,
) -> None:
    """References inside reviewed definitions resolve as a run resolves them (JD-2): a
    library Workflow that pins a step merged into the library only after the project
    pinned it runs, and its recording imports."""
    recorded, _step = await _library_run(world)

    imported = await world.threads.imports.import_recording(
        _request(world, recorded, await _recording(world, recorded))
    )

    assert imported.view.workflow_completed


async def test_what_a_caller_names_or_prose_mentions_passes_the_reference_scope(
    world: World,
) -> None:
    """Only a definition's structured pins that resolve count as the run's (JD-2): a
    version a caller names, such as agent instructions at the start or in a later settings
    change, passes the scope even when the Workflow pins it, and a version its prose
    mentions is no pin."""
    bogus = f"{ItemId.generate()}@{'1' * 40}"
    recorded, step = await _library_run(world, description=f"Formerly {bogus}.")
    recording = await _recording(world, recorded)
    settings = recording.entries[0].payload["settings"]
    assert isinstance(settings, dict)
    instructed = _started_with(recording, settings=settings | {"agent_instructions": step})
    titled = _started_with(recording, title=bogus)
    first, last = recording.entries[0], recording.entries[-1]
    change = {
        "kind": "settings_changed",
        "settings": settings | {"agent_instructions": step},
        "bindings": first.payload["bindings"],
        "previous_entry": 1,
    }
    changed = recording.model_copy(
        update={
            "entries": (
                *recording.entries,
                last.model_copy(update={"number": last.number + 1, "payload": change}),
            )
        }
    )

    unresolved = []
    for edited in (instructed, changed, titled):
        with pytest.raises(DmwError) as refused:
            await world.threads.imports.import_recording(_request(world, recorded, edited))
        assert refused.value.code is ErrorCode.INVALID_VALUE
        unresolved.append(refused.value.details["unresolved"])

    assert unresolved == [[step], [step], [bogus]]


async def test_a_version_the_project_lacks_is_refused_before_anything_is_written(
    world: World,
) -> None:
    recorded = await _finished_thread(world)
    recording = await _recording(world, recorded)
    workflow_ref = VersionRef.parse(str(recorded.view.workflow))
    unknown = f"{workflow_ref.item_id}@{'1' * 40}"
    edited = recording.model_copy(
        update={
            "entries": tuple(
                entry.model_copy(
                    update={
                        "payload": {
                            key: unknown if value == str(workflow_ref) else value
                            for key, value in entry.payload.items()
                        }
                    }
                )
                for entry in recording.entries
            )
        }
    )
    listed_before = await world.threads.reads.list_threads(
        world.project_id, reader=world.host, limit=50
    )

    with pytest.raises(DmwError) as refused:
        await world.threads.imports.import_recording(_request(world, recorded, edited))

    assert refused.value.code is ErrorCode.INVALID_VALUE
    unresolved = refused.value.details["unresolved"]
    assert isinstance(unresolved, list)
    assert unknown in unresolved
    listed_after = await world.threads.reads.list_threads(
        world.project_id, reader=world.host, limit=50
    )
    assert len(listed_after) == len(listed_before)


async def test_a_document_with_another_text_is_refused(world: World) -> None:
    recorded = await _finished_thread(world)
    recording = await _recording(world, recorded, text_sha256="sha256:" + "0" * 64)

    with pytest.raises(DmwError) as refused:
        await world.threads.imports.import_recording(_request(world, recorded, recording))

    assert refused.value.details["rule"] == "document_differs"


async def test_a_value_whose_digest_does_not_match_is_refused() -> None:
    output = ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.TEXT,
        value="Ortwin Fabelmann",
        digest="sha256-jcs:" + "0" * 64,
    )
    entry = ThreadEntry(
        thread_id=str(ThreadId.generate()),
        number=4,
        at=datetime(2026, 10, 20, tzinfo=UTC),
        author=user_author(UserId.generate()),
        payload=StepOutputPayload(
            kind="step_output", turn_id=str(TurnId.generate()), part="result", output=output
        ),
    )

    with pytest.raises(DmwError) as refused:
        require_recorded_digests((entry,))

    assert refused.value.details["entry_numbers"] == [4]


async def test_a_digest_in_the_old_form_is_refused_as_an_invalid_entry() -> None:
    """Q-133: recorded JSON digests are `sha256-jcs:`. One written before the migration
    (`sha256:`, even over the same bytes) is refused as an invalid entry, never compared."""
    thread_id, user_id = ThreadId.generate(), UserId.generate()

    def recording(digest: str) -> RecordedThread:
        output = {"output_kind": "value", "value_kind": "text", "value": "Ortwin", "digest": digest}
        return RecordedThread.model_validate(
            {
                "format": "dmw-thread-recording/1",
                "title": "A fictional run",
                "recorded": {
                    "project_id": str(ProjectId.generate()),
                    "thread_id": str(thread_id),
                    "user_ids": [str(user_id)],
                    "content_collection_id": str(ItemId.generate()),
                    "corpus_collection_id": None,
                },
                "documents": [],
                "change_set_ids": [],
                "entries": [
                    {
                        "number": 1,
                        "at": "2026-10-20T09:00:00Z",
                        "author": {"kind": "user", "user_id": str(user_id)},
                        "payload": {
                            "kind": "step_output",
                            "turn_id": str(TurnId.generate()),
                            "part": "result",
                            "output": output,
                        },
                    }
                ],
            }
        )

    assert entries_as_recorded(recording("sha256-jcs:" + "0" * 64))
    with pytest.raises(DmwError) as refused:
        entries_as_recorded(recording("sha256:" + "0" * 64))
    assert refused.value.details["rule"] == "valid entry"
