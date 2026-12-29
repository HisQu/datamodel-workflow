"""Spec (decision 4A; Johannes, 2 Nov; workflow-design-proposal.md 0.5, and the orchestrator's
option 2 of 2 Nov): a project's Runs imported from recordings a seed retired leave, found by
their import record's provenance in all three fields, with the records that are only their
own; nothing else does. One that people built on stays with everything it holds, and the
report gives counts only: a fork, a note in it, a comment on one of its entries,
a memory quoting it, a pin. It is closed first, conditional on the last entry its check read,
so an entry that lands meanwhile keeps it; a Run left closed by a retirement cut short is
finished. Asking again changes nothing, and a project that never imported them is left as it
was.

Fictional recordings in a disposable MongoDB only."""

from __future__ import annotations

import asyncio
import dataclasses
import logging
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from dmw.content.public.reviews import DiscussionSubject, SubjectKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.keyed_locks import KeyedLocks
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads import MemoryDraft, SourceDraft
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.message_entries import EntryMention
from dmw.threads.domain.placements import PlacementEvent
from dmw.threads.run_removal.persistence.records import RunRecords
from tests.threads.services.thread_actions.test_thread_import import (
    PROVENANCE,
    _finished_thread,
    _recording,
    _request,
)

if TYPE_CHECKING:
    from collections.abc import Hashable
    from contextlib import AbstractAsyncContextManager

    from dmw.kernel.ids import ThreadId
    from dmw.kernel.persistence.documents import Document
    from dmw.threads import LoadedThread, RetirementReport
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

COMMENT = "Mark the offices of Valdoria."
"""The person step's comment `_finished_thread` records."""
SERVICE_LOGGER = "dmw.threads.import_retirements.service"


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _retire(world: World) -> RetirementReport:
    """The fictional recording retired, as its seed's loader asks."""
    return await world.threads.import_retirements.retire(
        world.project_id, (PROVENANCE,), actor=world.host
    )


async def _another(world: World, first: LoadedThread, key: str) -> LoadedThread:
    """Another finished Run of `first`'s fictional Workflow, started under its own key."""
    return await _finished_thread(world, str(first.view.workflow), client_key=key)


async def _imported(
    world: World, recorded: LoadedThread, *, connector_version: str | None = None
) -> ThreadId:
    request = _request(world, recorded, await _recording(world, recorded))
    if connector_version is not None:
        request = dataclasses.replace(
            request,
            provenance=dataclasses.replace(PROVENANCE, connector_version=connector_version),
        )
    imported = await world.threads.imports.import_recording(request)
    return imported.thread.thread_id


async def _commented_entry(world: World, thread_id: ThreadId) -> ThreadEntryRef:
    """The imported person step's answer, which carries `COMMENT`."""
    entries = await world.threads.reads.entries(thread_id, after=0, limit=100)
    (answer,) = (entry for entry in entries if isinstance(entry.payload, HumanInputPayload))
    return ThreadEntryRef(thread_id=thread_id, entry_number=answer.number)


async def _stored(world: World, thread_id: ThreadId) -> dict[str, int]:
    """How many records of each kind name the Thread."""
    connection = world.connection
    value = thread_id.value
    return {
        "threads": await connection.document_collection("threads_threads").count({"_id": value}),
        "imports": await connection.document_collection("threads_imports").count({"_id": value}),
        **{
            name: await connection.document_collection(f"threads_{name}").count(
                {"thread_id": value}
            )
            for name in ("entries", "turns", "placements")
        },
    }


GONE = dict.fromkeys(("threads", "imports", "entries", "turns", "placements"), 0)


async def test_a_retired_run_nobody_built_on_leaves_and_nothing_else_does(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    recorded = await _finished_thread(world)
    seeded = await _imported(world, recorded)
    # Another recording, its provenance equal in two of the three fields: a person's own import.
    own = await _imported(world, await _another(world, recorded, "own"), connector_version="0.2.0")
    thread = await world.threads.storage.threads.find(seeded)
    assert thread is not None
    # Settling is no addition: the placement goes with the Run.
    await world.threads.placements.place(
        world.host, thread, PlacementEvent.SETTLE, snoozed_until=None
    )
    others = (recorded.thread.thread_id, own)
    before = {thread_id: await _stored(world, thread_id) for thread_id in others}
    assert (await _stored(world, seeded))["placements"] == 1

    with caplog.at_level(logging.INFO, logger=SERVICE_LOGGER):
        report = await _retire(world)
        again = await _retire(world)

    assert (report.retired, report.kept) == (1, 0)
    assert await _stored(world, seeded) == GONE
    assert {thread_id: await _stored(world, thread_id) for thread_id in others} == before
    assert (again.retired, again.kept) == (0, 0)
    assert [r.getMessage() for r in caplog.records if r.name == SERVICE_LOGGER] == [
        "Imported Runs retired",
        "Imported Runs retired",
    ]


async def test_a_retired_run_people_built_on_stays_whole_and_is_counted(world: World) -> None:
    first = await _finished_thread(world)
    noted = await _imported(world, first)
    await world.threads.conversation.append_message(
        noted, text="A fictional note.", mentions=(), client_key="note", actor=world.host
    )
    forked = await _imported(world, await _another(world, first, "forked"))
    fork = await world.threads.starts.fork(
        forked,
        project_id=world.project_id,
        at_entry=1,
        title="Continued from the example",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="fork",
    )
    commented = await _imported(world, await _another(world, first, "commented"))
    await world.content.discussions.comment(
        project_id=world.project_id,
        subject=DiscussionSubject(
            kind=SubjectKind.THREAD_ENTRY, value=str(await _commented_entry(world, commented))
        ),
        body="A fictional comment.",
        issue_id=None,
        at_version=None,
        change_set_id=None,
        actor=world.host,
    )
    quoted = await _imported(world, await _another(world, first, "quoted"))
    await world.threads.memories.memories.keep(
        world.project_id,
        MemoryDraft(
            title="The offices of Valdoria",
            note=None,
            sources=(SourceDraft(entry=await _commented_entry(world, quoted), quote=COMMENT),),
        ),
        world.host,
    )
    pinned = await _imported(world, await _another(world, first, "pinned"))
    thread = await world.threads.storage.threads.find(pinned)
    assert thread is not None
    await world.threads.placements.place(world.host, thread, PlacementEvent.PIN, snoozed_until=None)
    runs = (noted, forked, fork.thread.thread_id, commented, quoted, pinned)
    before = {thread_id: await _stored(world, thread_id) for thread_id in runs}

    report = await _retire(world)

    assert (report.retired, report.kept) == (0, 5)
    built_on = report.built_on
    assert (built_on.forks, built_on.discussions, built_on.memories, built_on.pins) == (1, 1, 1, 1)
    assert built_on.added_entries >= 1
    assert {thread_id: await _stored(world, thread_id) for thread_id in runs} == before
    for kept in runs:
        assert (await world.threads.runner.load(kept)).view.state is not ThreadState.CLOSED


async def test_another_threads_reference_keeps_a_retired_run(world: World) -> None:
    """A message in another Thread that names one of its entries is built on it: what keeps
    a Run from every removal (`RunRemoval.built_on`), counted as a reference."""
    first = await _finished_thread(world)
    referenced = await _imported(world, first)
    await world.threads.conversation.append_message(
        first.thread.thread_id,
        text="As the example shows.",
        mentions=(EntryMention(kind="entry", entry=f"{referenced}#1"),),
        client_key="reference",
        actor=world.host,
    )
    before = await _stored(world, referenced)

    report = await _retire(world)

    assert (report.retired, report.kept, report.built_on.references) == (0, 1, 1)
    assert await _stored(world, referenced) == before


async def _name_in_every_kind(world: World, project_id: ProjectId, run: ThreadId) -> None:
    """Stored records of a project that build on the Run or name it, one of each kind."""
    entry, batch = f"{run}#1", uuid4()
    named: Document = {"bindings": {"context_outputs": [entry]}}
    documents: dict[str, Document] = {
        "threads_entries": {"thread_id": uuid4(), "number": 1, "payload": named},
        "threads_threads": {"parent_thread_id": run.value, "start_intent": named},
        "threads_memories": {"sources": [{"entry": entry}]},
        "threads_batches": {"_id": batch, "plan_source": {"reference": entry}},
    }
    for name, document in documents.items():
        await world.connection.document_collection(name).insert_one(
            {"_id": uuid4(), "project_id": project_id.value, **document}
        )
    await world.connection.document_collection("threads_batch_items").insert_one(
        {"_id": f"{batch}#0", "batch_id": batch, "thread_id": run.value}
    )


async def test_every_kind_of_record_of_its_project_keeps_a_run(world: World) -> None:
    run = await _imported(world, await _finished_thread(world))
    await _name_in_every_kind(world, world.project_id, run)

    report = await _retire(world)

    built_on = report.built_on
    assert (report.kept, built_on.forks, built_on.memories, built_on.references) == (1, 1, 1, 4)


async def test_no_record_of_another_project_keeps_a_run(world: World) -> None:
    # Spec: a Run is kept by what its own project built on it (`RunRecords.built_on`).
    run = await _imported(world, await _finished_thread(world))
    await _name_in_every_kind(world, ProjectId.generate(), run)

    report = await _retire(world)

    assert (report.retired, report.kept) == (1, 0)
    assert await _stored(world, run) == GONE


async def test_a_batch_planned_while_the_check_reads_keeps_a_run(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A batch stored after one check first read the project's batches still counts in it."""
    run = await _imported(world, await _finished_thread(world))
    batches = world.connection.document_collection("threads_batches")
    read_items = RunRecords._ids  # noqa: SLF001 - the reads after the first one
    planned: Document = {
        "_id": uuid4(),
        "project_id": world.project_id.value,
        "plan_source": {"reference": f"{run}#1"},
    }

    async def planned_meanwhile(records: RunRecords, name: str, query: Document) -> list[str]:
        if name == "threads_entries":
            await batches.insert_one(planned)
        return await read_items(records, name, query)

    monkeypatch.setattr(RunRecords, "_ids", planned_meanwhile)
    _, _, named = await RunRecords(world.connection).built_on(world.project_id, [run], [])

    assert named == [f"threads_batches/{planned['_id']}"]


async def test_the_close_is_conditional_on_the_entry_its_check_read(world: World) -> None:
    """The retirement closes a Run only if nothing was appended after the entry it checked
    (`Hosting.close`'s `expected_last_entry`); otherwise nothing is written."""
    imported = await _imported(world, await _finished_thread(world))
    checked = (await world.threads.runner.load(imported)).view.last_number
    await world.threads.conversation.append_message(
        imported, text="A note meanwhile.", mentions=(), client_key="meanwhile", actor=world.host
    )
    after_note = await _stored(world, imported)

    with pytest.raises(DmwError) as refused:
        await world.threads.hosting.close(
            imported, world.host, actor_administers_project=True, expected_last_entry=checked
        )

    assert refused.value.code is ErrorCode.THREAD_LOG_CONFLICT
    assert await _stored(world, imported) == after_note
    assert (await world.threads.runner.load(imported)).view.state is not ThreadState.CLOSED


def _asking_for(monkeypatch: pytest.MonkeyPatch, thread_id: ThreadId) -> asyncio.Event:
    """Set once anything asks for the Run's own lock from now on (`KeyedLocks.held`)."""
    asked = asyncio.Event()
    original = KeyedLocks.held

    def held(locks: KeyedLocks, key: Hashable) -> AbstractAsyncContextManager[None]:
        if key == thread_id:
            asked.set()
        return original(locks, key)

    monkeypatch.setattr(KeyedLocks, "held", held)
    return asked


async def test_a_message_is_checked_and_written_under_the_runs_lock(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol R1 S1: a retirement decides under the Run's lock, so a message checked before the
    retirement's look and written after it would be lost. The message's check and append
    wait for that lock: nothing is written before it has it."""
    imported = await _imported(world, await _finished_thread(world))
    before = await _stored(world, imported)

    async with world.threads.runner.locks.held(imported):
        asked = _asking_for(monkeypatch, imported)
        message = asyncio.create_task(
            world.threads.conversation.append_message(
                imported, text="A note.", mentions=(), client_key="waits", actor=world.host
            )
        )
        await asked.wait()
        assert await _stored(world, imported) == before, "written before it had the lock"
    await message

    assert (await _stored(world, imported))["entries"] > before["entries"]


async def test_a_reopening_is_decided_and_written_under_the_runs_lock(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol R2 S2: reopening is the one change a closed Run allows. A retirement closes the Run,
    then checks and removes it under its lock; a reopening that waited for that lock meets a
    Run that is gone, and nothing is left of it."""
    imported = await _imported(world, await _finished_thread(world))
    last = (await world.threads.runner.load(imported)).view.last_number
    await world.threads.hosting.close(
        imported, world.host, actor_administers_project=True, expected_last_entry=last
    )
    closed = await _stored(world, imported)

    async with world.threads.runner.locks.held(imported):
        asked = _asking_for(monkeypatch, imported)
        reopening = asyncio.create_task(world.threads.hosting.reopen(imported, world.host))
        await asked.wait()
        assert await _stored(world, imported) == closed, "written before it had the lock"
        await RunRecords(world.connection).remove(imported)
    with pytest.raises(DmwError):
        await reopening

    assert await _stored(world, imported) == GONE


async def test_a_pin_waiting_on_a_removed_run_fails(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol R1 S3: a pin that waited for the Run's lock while a retirement removed the Run
    reads it again and is refused; no placement is left for a Run that is gone."""
    imported = await _imported(world, await _finished_thread(world))
    thread = await world.threads.storage.threads.find(imported)
    assert thread is not None

    async with world.threads.runner.locks.held(imported):
        asked = _asking_for(monkeypatch, imported)
        pin = asyncio.create_task(
            world.threads.placements.place(
                world.host, thread, PlacementEvent.PIN, snoozed_until=None
            )
        )
        await asked.wait()
        await RunRecords(world.connection).remove(imported)
    with pytest.raises(DmwError):
        await pin

    assert await _stored(world, imported) == GONE


async def test_a_run_a_cut_short_retirement_left_closed_is_finished(world: World) -> None:
    imported = await _imported(world, await _finished_thread(world))
    last = (await world.threads.runner.load(imported)).view.last_number
    await world.threads.hosting.close(
        imported, world.host, actor_administers_project=True, expected_last_entry=last
    )

    report = await _retire(world)

    assert (report.retired, report.kept) == (1, 0)
    assert await _stored(world, imported) == GONE


async def test_a_project_that_never_imported_them_is_left_as_it_was(world: World) -> None:
    recorded = await _finished_thread(world)
    own = await _imported(world, recorded, connector_version="0.2.0")
    runs = (recorded.thread.thread_id, own)
    before = {thread_id: await _stored(world, thread_id) for thread_id in runs}

    report = await _retire(world)

    assert (report.retired, report.kept) == (0, 0)
    assert {thread_id: await _stored(world, thread_id) for thread_id in runs} == before
