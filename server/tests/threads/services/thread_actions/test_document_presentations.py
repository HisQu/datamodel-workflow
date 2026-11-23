"""Spec: a project's presentation of one document (F84 K-07, D-07, D-15). Documents starts a
run of the Workflow that presents documents about one document version, bound to the
project's hosted source that holds what the Workflow reads; the same key gives the same
Thread. An acceptance starts none (PC-2). MongoDB and real Git; fictional data and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content.git_host.model import MirrorIn
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from tests.source_control.live_git import git, new_local_repository
from tests.threads.hub_support import connected
from tests.threads.knowledge_recording.acceptance_support import (
    accept_workflow,
    answer_step,
    waiting_request,
)
from tests.threads.presentation_support import (
    instance_data_result,
    mirroring_world,
    presentation_workflow,
    second_document,
)
from tests.threads.process_support import TOOL_RUNS
from tests.threads.source_update_support import advance, source
from tests.threads.start_support import cut_off_after_the_record

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from tests.threads.support import World


pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def world(tmp_path: Path) -> AsyncIterator[World]:
    """The fictional world, whose hosted sources may mirror a local repository."""
    async with mirroring_world(tmp_path) as built:
        yield built


async def test_documents_starts_a_presentation_bound_to_the_source_it_reads(
    world: World, tmp_path: Path
) -> None:
    _upstream, version = await source(world, tmp_path)
    presents = await presentation_workflow(world, "README.md")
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
    # Documents renders a due page by itself under the due state's own key: once that Run has
    # ended, its key still returns it, so opening the document again starts no second one.
    await world.threads.hosting.close(started, world.host, actor_administers_project=False)
    after_end = await presentations.start(
        world.project_id,
        corpus_version=None,
        subject=bindings.subject,
        actor=world.host,
        client_key="render-1",
    )
    assert after_end == started, "an ended Run's key still gives that Run"
    loaded = await world.threads.runner.load(started)
    assert loaded.thread.workflow == str(presents)
    assert loaded.view.bindings.corpus_version == bindings.corpus_version
    assert loaded.view.bindings.subject == bindings.subject
    assert loaded.view.bindings.source_version == str(version)


async def test_a_presentation_start_cut_off_is_completed_as_meant_after_its_source_moved(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol R3-2, as BA16-06: the same request after a stop returns the run it began, bound
    to the source it was meant with, not refused for today's source."""
    upstream, version = await source(world, tmp_path)
    await presentation_workflow(world, "README.md")
    subject = world.bindings.subject
    assert subject is not None
    presentations = world.threads.knowledge.presentations
    cut_off_after_the_record(monkeypatch, subject)
    with pytest.raises(DmwError):
        await presentations.start(
            world.project_id,
            corpus_version=None,
            subject=subject,
            actor=world.host,
            client_key="render-3",
        )
    await advance(world, upstream, version)

    started = await presentations.start(
        world.project_id,
        corpus_version=None,
        subject=subject,
        actor=world.host,
        client_key="render-3",
    )

    loaded = await world.threads.runner.load(started)
    assert loaded.view.bindings.source_version == str(version), "as it was meant"


async def test_a_key_reused_for_another_document_never_returns_the_first_documents_run(
    world: World, tmp_path: Path
) -> None:
    """Sol R4-1: the key names the request with its document, so the client's key for
    another document is another run, never the first one's."""
    await source(world, tmp_path)
    await presentation_workflow(world, "README.md")
    corpus_version, second = await second_document(world)
    first = world.bindings.subject
    assert first is not None
    presentations = world.threads.knowledge.presentations

    runs = [
        await presentations.start(
            world.project_id,
            corpus_version=corpus_version,
            subject=subject,
            actor=world.host,
            client_key="render-4",
        )
        for subject in (first, second)
    ]

    assert runs[0] != runs[1]
    subjects = [(await world.threads.runner.load(run)).view.bindings.subject for run in runs]
    assert subjects == [first, second]


async def test_no_source_holding_what_it_reads_starts_nothing(world: World, tmp_path: Path) -> None:
    await source(world, tmp_path)
    await presentation_workflow(world, "src/viewer.py")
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


async def test_an_acceptance_starts_no_presentation(world: World, tmp_path: Path) -> None:
    """PC-2 (Johannes, 28 Oct: "Yes take the recommendation"): accepting instance data starts
    nothing; a person runs the presentation on request, and Documents shows the data live."""
    await source(world, tmp_path)
    presents = await presentation_workflow(world, "README.md")
    await accept_workflow(world)
    corpus_version, second = await second_document(world)
    first = world.bindings.subject
    assert first is not None
    curator = world.host
    world.curation.curators.add(curator)
    result = await instance_data_result(world, corpus_version, [first, second])
    step = await world.threads.knowledge.acceptance_threads.ensure(result, curator)
    request = await waiting_request(world, step)

    async with connected(world, features=[TOOL_RUNS]):
        await answer_step(world, step, request, choice="accept", actor=curator, key="accept")
    await world.threads.recover()
    await world.threads.wakes.settled()  # what recovery woke has advanced

    listed = await world.threads.reads.list_threads(world.project_id, limit=50)
    runs = [
        thread
        for thread in listed
        if (await world.threads.runner.load(ThreadId.parse(thread.thread_id))).thread.workflow
        == str(presents)
    ]
    assert runs == [], "no run of the presentation, also not after a restart"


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
    await presentation_workflow(world, "README.md", "rg_json/rg1.json")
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
    await presentation_workflow(world, "README.md", "rg_json/rg1.json")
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
