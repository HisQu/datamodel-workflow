"""Spec: the presentation runs an acceptance is due are delivered durably (F84 D-07;
BA15C-02, Sol F1). `ResultAcceptances` notes them in `threads_presentations_due` before the
answer is appended; the answer is the fast path, startup and every maintenance round deliver
what is still due, whatever became of the answer's Thread, each document on its own, a run
made earlier as it was started. MongoDB and real Git; fictional data and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content.public.versioning import CollectionKind
from dmw.data import (
    CurationDecisionKind,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.persistence.presentations_due import PresentationDue, PresentationDueRepository
from dmw.threads.services.thread_actions.thread_control import Hosting
from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
from tests.threads.hub_support import connected
from tests.threads.knowledge_recording.test_result_acceptance import (
    _accept_workflow,
    _answer,
    _waiting_request,
)
from tests.threads.presentation_support import (
    instance_data_result,
    mirroring_world,
    presentation_workflow,
    second_document,
)
from tests.threads.process_support import TOOL_RUNS
from tests.threads.source_update_support import advance, source

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Mapping
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.kernel.ids import ConnectorId, ProjectId, UserId
    from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
    from dmw.threads.knowledge_recording.acceptance_threads import AcceptanceStep
    from dmw.threads.services.turns.runner_parts import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def world(tmp_path: Path) -> AsyncIterator[World]:
    """The fictional world, whose hosted sources may mirror a local repository."""
    async with mirroring_world(tmp_path) as built:
        yield built


async def _waiting_acceptance(world: World, tmp_path: Path) -> tuple[AcceptanceStep, int, str, str]:
    """A two-document result whose acceptance step waits for the World's host, a curator: the
    step, its request entry and the two documents."""
    await source(world, tmp_path / "source")
    await presentation_workflow(world, "README.md")
    await _accept_workflow(world)
    corpus_version, second = await second_document(world)
    first = world.bindings.subject
    assert first is not None
    world.curation.curators.add(world.host)
    result = await instance_data_result(world, corpus_version, [first, second])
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
