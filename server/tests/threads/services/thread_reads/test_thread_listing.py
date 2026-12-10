"""The Thread list (Q-61) and its project-wide live updates (Q-62): each line's status
matches the log without folding it, and a project's followers get every change in order
and the whole list again when they subscribe again. Fictional texts only."""

from __future__ import annotations

import asyncio
import json
from functools import partial
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.ids import ThreadId
from dmw.threads import ThreadListing, ThreadState, TurnKind, thread_facts
from dmw.threads.domain.thread_status import StepDisplayState, ThreadDisplayStatus
from tests.content.mongo_support import mongo_test_settings
from tests.support import at
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected
from tests.threads.support import threads_settings_toml
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings
    from dmw.threads import LoadedThread, ThreadOverview
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def threads_settings(tmp_path: Path) -> DmwSettings:
    """The `world` fixture over a `test_gaps2_` database."""
    return mongo_test_settings(
        tmp_path,
        extra_configuration=threads_settings_toml(),
    )


class FakeBrowser:
    def __init__(self) -> None:
        self.messages: list[dict[str, JsonValue]] = []

    async def send(self, text: str) -> None:
        self.messages.append(json.loads(text))

    async def close(self) -> None:
        """Only a browser that fell behind is closed; this one reads everything."""

    def of_type(self, message_type: str) -> list[dict[str, JsonValue]]:
        return [message for message in self.messages if message["type"] == message_type]

    def lines_of(self, thread_id: ThreadId) -> list[ThreadListing]:
        return [
            ThreadListing.model_validate(message["thread"])
            for message in self.of_type("thread_listed")
            if at(message, "thread", "thread_id") == str(thread_id)
        ]

    def listed(self) -> list[ThreadListing]:
        (first,) = self.of_type("thread_list")
        threads = first["threads"]
        assert isinstance(threads, list)
        return [ThreadListing.model_validate(thread) for thread in threads]


async def _start(world: World, key: str) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title=f"Fictional Thread {key}",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key=key,
    )


async def _append_notes(world: World, thread_id: ThreadId, prefix: str, count: int) -> None:
    await asyncio.gather(
        *(
            world.threads.conversation.append_message(
                thread_id,
                text=f"Fictional note {prefix}{index}",
                mentions=(),
                client_key=f"{prefix}-{index}",
                actor=world.host,
            )
            for index in range(count)
        )
    )


async def _listed(world: World, thread_id: ThreadId) -> ThreadListing:
    listings = await world.threads.reads.list_threads(world.project_id, reader=world.host, limit=50)
    (listed,) = [listing for listing in listings if listing.thread_id == str(thread_id)]
    return listed


async def _assert_matches_log(
    world: World, read_line: Callable[[], Awaitable[ThreadListing]]
) -> None:
    """The line's status is the overview's, which folds the whole log (W-22): the same
    projection at the same revision, but for the waiting tools only the overview reads.
    The two are read one after the other, and every append, turn-record change and
    projection write moves the revision, so they are compared once both read one revision.
    `read_line` reads the line again: the list's, or the last one a follower got."""

    async def one_revision() -> tuple[ThreadListing, ThreadOverview] | None:
        listed = await read_line()
        overview = await world.threads.reads.overview(ThreadId.parse(listed.thread_id))
        same = listed.projection.revision == overview.loaded.thread.revision
        return (listed, overview) if same else None

    listed, overview = await wait_until(one_revision, "the line and the overview at one revision")
    view = overview.loaded.view
    assert listed.last_entry_number == view.last_number
    assert listed.state is view.state
    assert listed.host == view.host
    folded = thread_facts(overview).projection
    assert listed.projection == folded.model_copy(
        update={"waits": [wait.model_copy(update={"tool": None}) for wait in folded.waits]}
    )


async def test_list_status_matches_the_log_under_concurrent_appends(world: World) -> None:
    first = (await _start(world, "first")).thread.thread_id
    second = (await _start(world, "second")).thread.thread_id
    await asyncio.gather(_append_notes(world, first, "a", 12), _append_notes(world, second, "b", 7))
    for thread_id, notes in ((first, 12), (second, 7)):
        listed = await _listed(world, thread_id)
        assert listed.last_entry_number == 1 + notes
        await _assert_matches_log(world, partial(_listed, world, thread_id))

    async with connected(world) as socket:
        await world.threads.hosting.attach(first, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        await _append_notes(world, first, "c", 3)

        async def working_listing() -> ThreadListing | None:
            listed = await _listed(world, first)
            return (
                listed if listed.projection.display_status is ThreadDisplayStatus.WORKING else None
            )

        working = await wait_until(working_listing, "the working thread projection")
        assert working.state is ThreadState.LIVE
        assert working.projection.display_status is ThreadDisplayStatus.WORKING
        assert working.projection.current_step is not None
        assert working.projection.current_step.display_state is StepDisplayState.RUNNING
        await _assert_matches_log(world, partial(_listed, world, first))
        written_during_step = tuple(
            message.number
            for message in (
                await world.threads.reads.overview(first)
            ).loaded.view.uncovered_messages
        )
        assert len(written_during_step) == 3

        socket.push(
            "turn.finished",
            finished_payload(turn_id, outcome="failed", provider_contact="possible"),
        )
        await socket.wait_for("turn.finished.ack")
        # Every message is a request to the agent (F70): the notes written while the step ran
        # go into their sender's next turn (Q-19), the reply that opens once the step failed.
        await socket.wait_for("turn.start", count=2)

        async def failed_listing() -> ThreadListing | None:
            listed = await _listed(world, first)
            step = listed.projection.current_step
            return listed if step and step.display_state is StepDisplayState.FAILED else None

        failed = await wait_until(failed_listing, "the failed step projection")
        assert failed.projection.current_step is not None
        assert failed.projection.current_step.display_state is StepDisplayState.FAILED
        assert failed.projection.display_status is ThreadDisplayStatus.WORKING, "a reply runs"
        reply = (await world.threads.reads.overview(first)).loaded.view.open_turn
        assert reply is not None
        assert reply.turn_id != turn_id
        assert (reply.turn_kind, reply.covers) == (TurnKind.REPLY, written_during_step)
        # What the Thread shows can change with no entry while the line is read, as the reply's
        # delivery does: the line and the overview still agree at one revision.
        await world.threads.storage.threads.note_runtime_changed(first)
        await _assert_matches_log(world, partial(_listed, world, first))


async def test_project_followers_get_each_change_in_order_and_the_list_on_resubscribe(
    world: World,
) -> None:
    live = world.threads.live
    thread_id = (await _start(world, "followed")).thread.thread_id
    browser = FakeBrowser()
    connection = live.open(browser, world.host)
    await live.subscribe_project(connection, world.project_id, 50)
    assert [line.thread_id for line in browser.listed()] == [str(thread_id)]

    await _append_notes(world, thread_id, "n", 10)
    lines = browser.lines_of(thread_id)
    numbers = [line.last_entry_number for line in lines]
    assert numbers == sorted(numbers), "a later line never carries an older entry"
    assert numbers[-1] == 11
    revisions = [line.projection.revision for line in lines]
    assert revisions == sorted(set(revisions)), "each later line has a newer revision"
    assert len(lines) == len({line.model_dump_json() for line in lines}), "no line twice"

    async def last_line() -> ThreadListing:
        return browser.lines_of(thread_id)[-1]

    await _assert_matches_log(world, last_line)

    started = (await _start(world, "started-meanwhile")).thread.thread_id
    assert browser.lines_of(started), "a new Thread of the project is announced"

    live.close(connection)
    await _append_notes(world, thread_id, "m", 2)
    again = FakeBrowser()
    resumed = live.open(again, world.host)
    await live.subscribe_project(resumed, world.project_id, 50)
    listed = {line.thread_id: line for line in again.listed()}
    assert set(listed) == {str(thread_id), str(started)}
    assert listed[str(thread_id)].last_entry_number == 13, "missed changes are in the list"

    live.unsubscribe_project(resumed, world.project_id)
    await _append_notes(world, thread_id, "u", 1)
    assert not again.of_type("thread_listed"), "nothing after unsubscribing"
    assert len(browser.messages) == len(browser.of_type("thread_list")) + len(
        browser.of_type("thread_listed")
    )
