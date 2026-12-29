"""The Thread log (threads.md T-1, T-3, T-10): one gap-free order under many writers,
idempotent retries, conditional appends that lose cleanly, and forks by reference."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.threads.domain.entries import user_author
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog
from tests.threads.fictional_threads import NO_SCREENING

if TYPE_CHECKING:
    from dmw.kernel.config import DmwSettings
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

WRITERS = 40


async def _free_thread(world: World, key: str = "start-1") -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional conversation",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key=key,
    )


def _message(world: World, text: str, key: str | None) -> EntryDraft:
    return EntryDraft(
        author=user_author(world.host),
        payload=MessagePayload(kind="message", text=text, mentions=()),
        idempotency_key=key,
        search_text=text,
    )


async def test_many_concurrent_writers_produce_one_gap_free_order(
    world: World, threads_settings: DmwSettings
) -> None:
    loaded = await _free_thread(world)
    # Writers on separate database connections, as separate processes would be.
    async with (
        open_mongo_database_connection(threads_settings.mongo) as first,
        open_mongo_database_connection(threads_settings.mongo) as second,
    ):
        logs = [
            ThreadLog(
                ThreadsStorage(connection, NO_SCREENING),
                events=EventBus(),
                now=world.clock.now,
                retry_limit=threads_settings.threads.append_retry_limit * 10,
            )
            for connection in (first, second)
        ]
        appended = await asyncio.gather(
            *(
                logs[index % 2].append(
                    loaded.thread,
                    _message(world, f"Note {index}", f"note-{index}"),
                    expected_last=None,
                )
                for index in range(WRITERS)
            )
        )

    numbers = sorted(item.entry.number for item in appended)
    assert numbers == list(range(2, WRITERS + 2)), "every writer got its own number, no gaps"
    path = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=WRITERS + 5)
    assert [entry.number for entry in path] == list(range(1, WRITERS + 2))
    texts = [entry.payload.text for entry in path[1:] if isinstance(entry.payload, MessagePayload)]
    assert sorted(texts) == sorted(f"Note {index}" for index in range(WRITERS))


async def test_idempotent_retries_never_duplicate(world: World) -> None:
    loaded = await _free_thread(world)
    first = await world.threads.conversation.append_message(
        loaded.thread.thread_id,
        text="Hello, fictional team.",
        mentions=(),
        client_key="m-1",
        actor=world.host,
    )
    retries = await asyncio.gather(
        *(
            world.threads.conversation.append_message(
                loaded.thread.thread_id,
                text="Hello, fictional team.",
                mentions=(),
                client_key="m-1",
                actor=world.host,
            )
            for _ in range(10)
        )
    )

    assert {entry.number for entry in retries} == {first.number}
    path = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=50)
    assert [entry.kind.value for entry in path] == ["thread_started", "message"]

    with pytest.raises(DmwError) as conflict:
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text="Something else.",
            mentions=(),
            client_key="m-1",
            actor=world.host,
        )
    assert conflict.value.code is ErrorCode.IDEMPOTENCY_KEY_CONFLICT


async def test_starting_twice_with_one_key_gives_one_thread(world: World) -> None:
    first, second = await asyncio.gather(_free_thread(world, "same"), _free_thread(world, "same"))

    assert first.thread.thread_id == second.thread.thread_id
    assert first.view.last_number == 1


async def test_conditional_append_rejects_a_stale_decision(world: World) -> None:
    loaded = await _free_thread(world)
    log = ThreadLog(world.threads.storage, events=world.events, now=world.clock.now, retry_limit=5)
    await log.append(loaded.thread, _message(world, "First", None), expected_last=1)

    with pytest.raises(DmwError) as stale:
        await log.append(loaded.thread, _message(world, "Late decision", None), expected_last=1)

    assert stale.value.code is ErrorCode.THREAD_LOG_CONFLICT
    assert stale.value.details["last_entry_number"] == 2
    path = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=10)
    assert len(path) == 2, "nothing was written by the losing decision"


async def test_two_racing_conditional_appends_write_once(world: World) -> None:
    loaded = await _free_thread(world)
    log = ThreadLog(world.threads.storage, events=world.events, now=world.clock.now, retry_limit=5)

    results = await asyncio.gather(
        *(
            log.append(loaded.thread, _message(world, f"Decision {index}", None), expected_last=1)
            for index in range(5)
        ),
        return_exceptions=True,
    )

    written = [result for result in results if not isinstance(result, BaseException)]
    refused = [result for result in results if isinstance(result, DmwError)]
    assert len(written) == 1
    assert len(refused) == 4
    assert all(error.code is ErrorCode.THREAD_LOG_CONFLICT for error in refused)


async def test_fork_continues_numbering_and_refers_to_its_parent(world: World) -> None:
    loaded = await _free_thread(world)
    for index in range(4):
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text=f"Point {index}",
            mentions=(),
            client_key=f"p{index}",
            actor=world.host,
        )
    parent = loaded.thread.thread_id

    first_fork = await world.threads.starts.fork(
        parent,
        project_id=world.project_id,
        at_entry=3,
        title="First fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="fork-a",
    )
    second_fork = await world.threads.starts.fork(
        parent,
        project_id=world.project_id,
        at_entry=3,
        title="Second fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=world.host,
        client_key="fork-b",
    )
    await world.threads.conversation.append_message(
        first_fork.thread.thread_id,
        text="Only in the first fork",
        mentions=(),
        client_key="f1",
        actor=world.host,
    )

    for fork in (first_fork, second_fork):
        assert str(fork.thread.parent) == f"{parent}#3"
        assert fork.thread.first_own_number == 4
    first_path = await world.threads.reads.entries(first_fork.thread.thread_id, after=0, limit=50)
    assert [entry.number for entry in first_path] == [1, 2, 3, 4, 5]
    assert [entry.thread_id for entry in first_path[:3]] == [str(parent)] * 3
    assert first_path[3].kind.value == "fork_origin"
    second_path = await world.threads.reads.entries(second_fork.thread.thread_id, after=0, limit=50)
    assert [entry.number for entry in second_path] == [1, 2, 3, 4], "siblings never meet"
    parent_path = await world.threads.reads.entries(parent, after=0, limit=50)
    assert len(parent_path) == 5, "forks never write into their parent"
    forks = await world.threads.reads.forks_of(parent, reader=world.host)
    assert {fork.thread_id for fork in forks} == {
        str(first_fork.thread.thread_id),
        str(second_fork.thread.thread_id),
    }

    with pytest.raises(DmwError) as outside:
        await world.threads.starts.fork(
            parent,
            project_id=world.project_id,
            at_entry=9,
            title="Nowhere",
            bindings=None,
            workflow=None,
            continue_with_step=None,
            actor=world.host,
            client_key="fork-c",
        )
    assert outside.value.code is ErrorCode.INVALID_FORK_POINT
