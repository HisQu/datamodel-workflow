"""Spec: a presentation run whose start was cut off between its Thread record and its first
entry is completed by its start owner, as it was meant (BA15D-01). The due record goes only
once each document has one run that loads; the curator's being online or not changes neither,
repeated recovery starts nothing twice, and a source that moved meanwhile does not rebind the
run. MongoDB and real Git; fictional data and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.domain.entries import ThreadStartedPayload
from dmw.threads.services.thread_log.log import ThreadLog
from tests.threads.hub_support import connected
from tests.threads.knowledge_recording.test_result_acceptance import _answer
from tests.threads.presentation_support import mirroring_world
from tests.threads.process_support import TOOL_RUNS
from tests.threads.services.thread_actions.test_presentation_deliveries import (
    _runs,
    _still_due,
    _waiting_acceptance,
)
from tests.threads.source_update_support import advance

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.services.thread_log.log import AppendedEntry, EntryDraft
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def world(tmp_path: Path) -> AsyncIterator[World]:
    """The fictional world, whose hosted sources may mirror a local repository."""
    async with mirroring_world(tmp_path) as built:
        yield built


def cut_off_after_the_record(monkeypatch: pytest.MonkeyPatch, subject: str | None) -> None:
    """The first start about `subject` (any, for `None`) stops after its Thread record is
    written, before its first entry, as a server stop there leaves it."""
    append = ThreadLog.append
    stops = ["the first start"]

    async def stopping_append(
        self: ThreadLog, thread: ThreadRecord, draft: EntryDraft, *, expected_last: int | None
    ) -> AppendedEntry:
        started = draft.payload
        if (
            stops
            and isinstance(started, ThreadStartedPayload)
            and subject in {None, started.bindings.subject}
        ):
            stops.pop()
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A fictional stop.")
        return await append(self, thread, draft, expected_last=expected_last)

    monkeypatch.setattr(ThreadLog, "append", stopping_append)


async def _bound_source(world: World) -> CollectionVersionRef:
    (hosted,) = await world.content.hosting.list_repositories(
        world.project_id, CollectionKind.SOURCE
    )
    head = (await world.content.hosting.references(hosted.collection_id))["refs/heads/main"]
    return CollectionVersionRef(hosted.collection_id, head)


async def _one_loadable_run_each(
    world: World, documents: set[str], source_version: CollectionVersionRef
) -> list[ThreadId]:
    runs = await _runs(world, documents)
    assert {subject: len(threads) for subject, threads in runs.items()} == dict.fromkeys(
        documents, 1
    ), "one run each, however often recovery ran"
    loaded_runs = [
        await world.threads.runner.load(ThreadId.parse(thread_id)) for (thread_id,) in runs.values()
    ]
    for loaded in loaded_runs:
        assert isinstance(loaded.path[0].payload, ThreadStartedPayload), "it loads"
        assert loaded.view.bindings.source_version == str(source_version), "as it was meant"
    return [loaded.thread.thread_id for loaded in loaded_runs]


async def test_a_start_cut_off_is_completed_as_meant_with_the_curator_online(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    step, request, first, second = await _waiting_acceptance(world, tmp_path)
    bound = await _bound_source(world)
    cut_off_after_the_record(monkeypatch, first)

    async with connected(world, features=[TOOL_RUNS]):
        await _answer(world, step, request, choice="accept", actor=world.host, key="accept")
        assert await _still_due(world) == 1, "the first run is a record without an entry"
        await advance(world, tmp_path / "source" / "upstream", bound)

        await world.threads.recover()
        await world.threads.recover()
        await world.threads.knowledge.presentations.sweep()

    for thread_id in await _one_loadable_run_each(world, {first, second}, bound):
        loaded = await world.threads.runner.load(thread_id)
        assert loaded.thread.attached_connector == world.connector_id, "on the curator's PC"
    assert await _still_due(world) == 0


async def test_a_start_cut_off_is_completed_as_meant_with_the_curator_offline(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Offline, nothing is attached; the record still goes only once each run loads."""
    step, request, first, second = await _waiting_acceptance(world, tmp_path)
    bound = await _bound_source(world)
    cut_off_after_the_record(monkeypatch, first)

    await _answer(world, step, request, choice="accept", actor=world.host, key="accept")
    assert await _still_due(world) == 1, "the first run is a record without an entry"
    await advance(world, tmp_path / "source" / "upstream", bound)

    await world.threads.recover()
    await world.threads.recover()
    await world.threads.knowledge.presentations.sweep()

    await _one_loadable_run_each(world, {first, second}, bound)
    assert await _still_due(world) == 0
