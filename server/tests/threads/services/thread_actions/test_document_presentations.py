"""Spec: a project's presentation of one document (F84 K-07, D-07, D-15). Documents starts a
run of the Workflow that presents documents about one document version, bound to the
project's hosted source that holds what the Workflow reads; the same key gives the same
Thread. A curator's acceptance of instance data starts the presentation of its document, so
the page shows what was accepted. MongoDB and real Git; fictional data and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.content.git_host.model import MirrorIn
from dmw.content.process.tools import parse_tool
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import WorkflowPurpose
from dmw.content.public.versioning import CollectionKind
from dmw.data import (
    CurationDecisionKind,
    InstanceDataFacts,
    RecordedEvidence,
    RecordedStatement,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.persistence.presentations_due import PresentationDue, PresentationDueRepository
from dmw.threads.services.thread_actions.thread_control import Hosting
from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
from tests.content.fictional_corpora import REGISTER_RECORDS
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.data.knowledge import fictional_facts as fictional
from tests.source_control.live_git import git, new_local_repository
from tests.threads.hub_support import connected
from tests.threads.knowledge_recording.test_result_acceptance import (
    _accept_workflow,
    _answer,
    _waiting_request,
)
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
from tests.threads.source_update_support import advance, source
from tests.threads.support import World, build_world, threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Mapping
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.data import ResultKey
    from dmw.kernel.ids import ConnectorId, ProjectId, UserId
    from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
    from dmw.threads.knowledge_recording.acceptance_threads import AcceptanceStep
    from dmw.threads.services.turns.runner_parts import LoadedThread

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def world(tmp_path: Path) -> AsyncIterator[World]:
    """The fictional world, whose hosted sources may mirror a local repository."""
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=threads_settings_toml()
        + "\n[content.hosting]\nallow_local_mirrors = true\n",
    )
    async with mongo_test_connection(settings) as connection:
        built = await build_world(settings, connection)
        try:
            yield built
        finally:
            await built.threads.shut_down()
            await built.check_engine.stop()


PRESENTATION_TOOL: Final = """# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bc9"
# name = "present_fictional_document"
# description = "Present one fictional document with what was accepted on it."
# runtime = "python"
# model_use = "none"
#
# [inputs.statements]
# accepts = ["text"]
# required = true
#
# [inputs.viewer]
# accepts = ["source_version"]
# required = true
#
# [outputs.page]
# kind = "html_page"
#
# [limits]
# timeout_seconds = 60
# memory_megabytes = 256
# output_megabytes = 8
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = []
#
# [tool.uv]
# exclude-newer = "2026-10-01T00:00:00Z"
# ///
from dmw_tool_sdk import read_request, write_result
"""


async def _presentation(world: World, *paths: str) -> VersionRef:
    proposal = Proposal(world)
    tool = await proposal.add(parse_tool(PRESENTATION_TOOL.encode()).content)
    render = await proposal.add(
        tool_step(
            tool,
            name="Present the fictional document",
            inputs={
                "statements": {
                    "source": "selector",
                    "selector": {"kind": "accepted_instance_data", "version": 2},
                },
                "viewer": {
                    "source": "selector",
                    "selector": {"kind": "source_version", "version": 1, "paths": list(paths)},
                },
            },
        )
    )
    presents = workflow([use("render", render)]).model_copy(
        update={"purpose": WorkflowPurpose.PRESENT_DOCUMENTS}
    )
    reference = VersionRef.parse(await proposal.add(presents))
    await proposal.merge()
    return reference


async def test_documents_starts_a_presentation_bound_to_the_source_it_reads(
    world: World, tmp_path: Path
) -> None:
    _upstream, version = await source(world, tmp_path)
    presents = await _presentation(world, "README.md")
    bindings = world.bindings
    assert bindings.corpus_version is not None
    assert bindings.subject is not None
    presentations = world.threads.knowledge.presentations

    # Documents names the document version only; its corpus's latest version holds it.
    started = await presentations.start(
        world.project_id,
        corpus_version=None,
        subject=bindings.subject,
        actor=world.host,
        client_key="render-1",
    )
    again = await presentations.start(
        world.project_id,
        corpus_version=None,
        subject=bindings.subject,
        actor=world.host,
        client_key="render-1",
    )

    assert again == started, "the same key gives the same Thread"
    loaded = await world.threads.runner.load(started)
    assert loaded.thread.workflow == str(presents)
    assert loaded.view.bindings.corpus_version == bindings.corpus_version
    assert loaded.view.bindings.subject == bindings.subject
    assert loaded.view.bindings.source_version == str(version)


async def test_no_source_holding_what_it_reads_starts_nothing(world: World, tmp_path: Path) -> None:
    await source(world, tmp_path)
    await _presentation(world, "src/viewer.py")
    bindings = world.bindings
    assert bindings.corpus_version is not None
    assert bindings.subject is not None

    with pytest.raises(DmwError) as refused:
        await world.threads.knowledge.presentations.start(
            world.project_id,
            corpus_version=bindings.corpus_version,
            subject=bindings.subject,
            actor=world.host,
            client_key="render-2",
        )

    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def _second_document(world: World) -> tuple[str, str]:
    """A second fictional entry imported into the World's corpus: the new corpus version and
    the entry's document version."""
    corpus = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    imported = await world.content.corpora.import_documents(
        corpus_id=corpus.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS[1:2], mode=ImportMode.UPSERT, segmentation=None
        ),
        expected_version=corpus.commit,
        actor=world.host,
    )
    second = await world.content.corpora.open_document_in_version(
        imported.version, imported.added_item_ids[0]
    )
    return str(imported.version), str(second.reference)


async def _instance_data_result(
    world: World, corpus_version: str, documents: list[str]
) -> ResultKey:
    """A fictional instance-data result of a run on the World's corpus, with one statement on
    each of `documents` (a selection's result names them all)."""
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional extraction",
        workflow=world.workflow,
        bindings=world.bindings.model_copy(update={"corpus_version": corpus_version}),
        settings=world.settings(),
        actor=world.host,
        client_key="extract",
    )
    facts = fictional.agent_facts(output_entry=7)
    facts = facts.model_copy(
        update={
            "project_id": str(world.project_id),
            "thread_id": str(started.thread.thread_id),
            "document": documents[0],
            "documents": tuple(sorted(documents)),
            "label_list": None,
            "annotations": (),
            "labels": (),
            "generation": facts.generation.model_copy(update={"step_key": "annotate"}),
            "instance_data": InstanceDataFacts(
                model=str(world.bindings.content_version),
                statements=tuple(
                    RecordedStatement(
                        triples=(f'<urn:dmw:entity:e{n}> <http://example.invalid/name> "E{n}" .',),
                        evidence=(
                            RecordedEvidence(
                                segment=f"{document}#entry.1", start=0, end=3, quote="Odo"
                            ),
                        ),
                        note="",
                    )
                    for n, document in enumerate(documents)
                ),
            ),
        }
    )
    world.knowledge.recorded.append(facts)
    return facts.key


async def test_an_acceptance_presents_each_of_its_documents_again(
    world: World, tmp_path: Path
) -> None:
    """Review S1, S4: a run for each document the result names, on the curator's online
    connector."""
    _upstream, version = await source(world, tmp_path)
    presents = await _presentation(world, "README.md")
    await _accept_workflow(world)
    corpus_version, second = await _second_document(world)
    first = world.bindings.subject
    assert first is not None
    curator = world.host
    world.curation.curators.add(curator)
    result = await _instance_data_result(world, corpus_version, [first, second])
    step = await world.threads.knowledge.acceptance_threads.ensure(result, curator)
    request = await _waiting_request(world, step)

    async with connected(world, features=[TOOL_RUNS]):
        await _answer(world, step, request, choice="accept", actor=curator, key="accept")

    listed = await world.threads.reads.list_threads(world.project_id, limit=50)
    started = {
        thread.subject: await world.threads.runner.load(ThreadId.parse(thread.thread_id))
        for thread in listed
        if thread.subject in {first, second} and thread.title != "A fictional extraction"
    }
    assert set(started) == {first, second}, "one run for each document the result names"
    for loaded in started.values():
        assert loaded.thread.workflow == str(presents)
        assert loaded.view.bindings.source_version == str(version)
        assert loaded.view.bindings.corpus_version == corpus_version
        assert loaded.thread.attached_connector == world.connector_id, "on the curator's PC"


async def _hosted(world: World, folder: Path, files: dict[str, str]) -> None:
    """Another hosted source of the project, with exactly `files` on its `main`."""
    upstream = new_local_repository(folder)
    for name, content in files.items():
        (upstream / name).parent.mkdir(parents=True, exist_ok=True)
        (upstream / name).write_text(content, encoding="utf-8")
    assert git("add", "-A", cwd=upstream).returncode == 0
    assert git("commit", "-q", "-m", "Fictional", cwd=upstream).returncode == 0
    hosted = await world.content.hosting.create(
        project_id=world.project_id,
        kind=CollectionKind.SOURCE,
        name=folder.name,
        actor=world.host,
    )
    await world.content.hosting.configure_mirror(
        hosted.collection_id, MirrorIn(str(upstream), ("main",), None)
    )
    await world.content.hosting.fetch_mirror(hosted.collection_id)


async def test_a_source_holding_only_some_of_what_it_reads_is_not_bound(
    world: World, tmp_path: Path
) -> None:
    """BA15C-03: every path the presentation reads must name something in the source; a
    source with some of them is neither bound nor counted against the complete one."""
    _upstream, complete = await source(world, tmp_path)
    await _hosted(world, tmp_path / "partial", {"README.md": "Fictional.\n"})
    await _presentation(world, "README.md", "rg_json/rg1.json")
    bindings = world.bindings
    assert bindings.subject is not None
    presentations = world.threads.knowledge.presentations

    started = await presentations.start(
        world.project_id,
        corpus_version=None,
        subject=bindings.subject,
        actor=world.host,
        client_key="render-complete",
    )

    loaded = await world.threads.runner.load(started)
    assert loaded.view.bindings.source_version == str(complete)


async def test_a_source_holding_only_some_of_what_it_reads_alone_starts_nothing(
    world: World, tmp_path: Path
) -> None:
    await _hosted(world, tmp_path / "partial", {"README.md": "Fictional.\n"})
    await _presentation(world, "README.md", "rg_json/rg1.json")
    assert world.bindings.subject is not None

    with pytest.raises(DmwError) as refused:
        await world.threads.knowledge.presentations.start(
            world.project_id,
            corpus_version=None,
            subject=world.bindings.subject,
            actor=world.host,
            client_key="render-partial",
        )

    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def _waiting_acceptance(world: World, tmp_path: Path) -> tuple[AcceptanceStep, int, str, str]:
    """A two-document result whose acceptance step waits for the World's host, a curator: the
    step, its request entry and the two documents."""
    await source(world, tmp_path / "source")
    await _presentation(world, "README.md")
    await _accept_workflow(world)
    corpus_version, second = await _second_document(world)
    first = world.bindings.subject
    assert first is not None
    world.curation.curators.add(world.host)
    result = await _instance_data_result(world, corpus_version, [first, second])
    step = await world.threads.knowledge.acceptance_threads.ensure(result, world.host)
    return step, await _waiting_request(world, step), first, second


def _runs_fail(monkeypatch: pytest.MonkeyPatch, failing: set[str]) -> None:
    """The runs of the documents in `failing` cannot start (a source read failing, say) until
    the test empties it."""
    start = ThreadStarts.start

    async def failing_start(
        self: ThreadStarts,
        *,
        project_id: ProjectId,
        title: str,
        workflow: VersionRef | None,
        bindings: ThreadBindings,
        settings: ThreadSettings | None,
        actor: UserId,
        client_key: str | None,
        continuing_job: bool = False,
        input_values: Mapping[str, JsonValue] | None = None,
    ) -> LoadedThread:
        if bindings.subject in failing:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A fictional source read failed.")
        return await start(
            self,
            project_id=project_id,
            title=title,
            workflow=workflow,
            bindings=bindings,
            settings=settings,
            actor=actor,
            client_key=client_key,
            continuing_job=continuing_job,
            input_values=input_values,
        )

    monkeypatch.setattr(ThreadStarts, "start", failing_start)


async def _runs(world: World, documents: set[str]) -> dict[str, list[str]]:
    """The presentation runs of each document, by subject."""
    runs: dict[str, list[str]] = {}
    for thread in await world.threads.reads.list_threads(world.project_id, limit=50):
        if thread.subject in documents and thread.title != "A fictional extraction":
            runs.setdefault(thread.subject, []).append(thread.thread_id)
    return runs


async def _still_due(world: World) -> int:
    return len(await world.threads.storage.presentations_due.page(None, 10))


async def test_runs_that_failed_to_start_are_started_by_the_next_round(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BA15C-02: a failure before the first start loses nothing. The acceptance stands, and
    the next maintenance round starts each document's run, once however often it runs."""
    step, request, first, second = await _waiting_acceptance(world, tmp_path)
    failing = {first, second}
    _runs_fail(monkeypatch, failing)

    await _answer(world, step, request, choice="accept", actor=world.host, key="accept")

    assert await _runs(world, {first, second}) == {}
    ((kind, _curator, _key),) = world.knowledge.decided.values()
    assert kind is CurationDecisionKind.ACCEPT, "the acceptance stands"
    assert await _still_due(world) == 1
    failing.clear()
    await world.threads.knowledge.presentations.sweep()
    await world.threads.knowledge.presentations.sweep()

    runs = await _runs(world, {first, second})
    assert {subject: len(threads) for subject, threads in runs.items()} == {first: 1, second: 1}
    assert await _still_due(world) == 0, "delivered"


async def test_a_stop_after_the_first_of_two_runs_is_completed_at_startup(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BA15C-02: each document is delivered on its own. After a stop that left the second
    run unstarted, startup delivers what is due: the missing run starts, the first stays the
    one already made."""
    step, request, first, second = await _waiting_acceptance(world, tmp_path)
    failing = {second}
    _runs_fail(monkeypatch, failing)
    await _answer(world, step, request, choice="accept", actor=world.host, key="accept")
    before = await _runs(world, {first, second})
    assert set(before) == {first}, "the first started; the second did not"
    failing.clear()

    await world.threads.recover()

    after = await _runs(world, {first, second})
    assert after == {first: before[first], second: after[second]}
    assert len(after[second]) == 1


async def test_a_closed_acceptance_thread_still_gets_its_runs_after_a_restart(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BA15C-02: what is due does not depend on the answer's Thread staying open: the curator
    closes it right after answering, the starts failed, the server restarts."""
    step, request, first, second = await _waiting_acceptance(world, tmp_path)
    failing = {first, second}
    _runs_fail(monkeypatch, failing)
    await _answer(world, step, request, choice="accept", actor=world.host, key="accept")
    await world.threads.hosting.close(step.thread_id, world.host, actor_administers_project=False)
    failing.clear()

    await world.threads.recover()

    runs = await _runs(world, {first, second})
    assert {subject: len(threads) for subject, threads in runs.items()} == {first: 1, second: 1}


async def test_a_stop_between_the_acceptance_and_its_due_record_is_answered_again(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BA15C-02: module D accepted, then the server stopped before the due record was written,
    so the answer was not appended. The curator answers again: D's decision is replayed, the
    record is written, and the runs start."""
    step, request, first, second = await _waiting_acceptance(world, tmp_path)
    note = PresentationDueRepository.note
    stops: list[str] = ["the first note"]

    async def stopping_note(self: PresentationDueRepository, due: PresentationDue) -> None:
        if stops:
            stops.pop()
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A fictional stop.")
        await note(self, due)

    monkeypatch.setattr(PresentationDueRepository, "note", stopping_note)
    with pytest.raises(DmwError):
        await _answer(world, step, request, choice="accept", actor=world.host, key="accept")
    ((kind, _curator, _key),) = world.knowledge.decided.values()
    assert kind is CurationDecisionKind.ACCEPT, "D accepted before the stop"
    assert await _runs(world, {first, second}) == {}

    await _answer(world, step, request, choice="accept", actor=world.host, key="accept")

    runs = await _runs(world, {first, second})
    assert {subject: len(threads) for subject, threads in runs.items()} == {first: 1, second: 1}
    assert await _still_due(world) == 0


async def test_a_run_made_earlier_keeps_its_bindings_when_the_source_moves_on(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol F1: the first document's run was made but not attached when the hosted source moved
    on; the next round attaches that run as it was started, and the record goes."""
    step, request, first, second = await _waiting_acceptance(world, tmp_path)
    (hosted,) = await world.content.hosting.list_repositories(
        world.project_id, CollectionKind.SOURCE
    )
    bound = (await world.content.hosting.references(hosted.collection_id))["refs/heads/main"]
    attach = Hosting.attach
    refusals = ["the first attach"]

    async def refusing_attach(
        self: Hosting, thread_id: ThreadId, connector_id: ConnectorId, actor: UserId
    ) -> LoadedThread:
        if refusals:
            refusals.pop()
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A fictional failed attach.")
        return await attach(self, thread_id, connector_id, actor)

    monkeypatch.setattr(Hosting, "attach", refusing_attach)
    async with connected(world, features=[TOOL_RUNS]):
        await _answer(world, step, request, choice="accept", actor=world.host, key="accept")
        assert await _still_due(world) == 1, "one run was not attached"
        await advance(
            world,
            tmp_path / "source" / "upstream",
            CollectionVersionRef(hosted.collection_id, bound),
        )

        await world.threads.knowledge.presentations.sweep()

    runs = await _runs(world, {first, second})
    assert {subject: len(threads) for subject, threads in runs.items()} == {first: 1, second: 1}
    for (thread_id,) in runs.values():
        loaded = await world.threads.runner.load(ThreadId.parse(thread_id))
        assert loaded.view.bindings.source_version == f"{hosted.collection_id}@{bound}"
    assert await _still_due(world) == 0
