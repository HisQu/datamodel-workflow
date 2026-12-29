"""Spec: ADR-0044; Johannes, 3 Nov 09:42 ("it should ofc run byitself its no agent eunning and
just tooling"); package 2's runner invariants and attacks (R-INV-1 to R-INV-3, RA-4, RA-5).
A change set whose head leaves a maintained item out of date rebuilds it by itself, on its
opener's PC: once per head, with the declared step and parameters; module B commits the result
at that head, and the item is fresh. A head that moves cancels the run and rebuilds the new
head; a result for the old head is never committed. A turn the PC refuses fails the rebuild with
the PC's own reason. Fictional content and identities."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import ReplaceItem
from dmw.content.public.services import MaintainedState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, ThreadId, TurnId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.maintained_rebuilds import ItemRebuildState, RebuildState
from dmw.threads.services.turns.turn_results import turn_finished_key
from tests.content.fictional_definitions import LABELS
from tests.content.process.maintained_support import (
    AUTHOR,
    fictional_world,
    properties_artifact,
)
from tests.support import admit_any_pins, at
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS
from tests.threads.tool_run_support import finish_run, request_of
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.public.project import ChangeSetView
    from dmw.threads.domain.maintained_rebuilds import MaintainedRebuild
    from tests.content.process.maintained_support import World as Rebuilt
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

BUILT_TEXT: Final = "# Fictional guideline, built again\n"


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _guideline(text: str) -> JsonValue:
    """What the fictional tool gives: an item holding a Markdown artifact."""
    return {
        "ref": None,
        "kind": "artifact",
        "content": {
            "kind": "artifact",
            "name": "Whatever the tool calls it",
            "media_type": "text/markdown",
            "schema": "markdown",
            "derived_from": [],
            "content": text,
        },
    }


async def _changed(world: World) -> tuple[Rebuilt, ChangeSetView, ConnectorId]:
    """`main` holds a fresh guideline kept up to date from the label list; a change set
    edits the label list. The author has a connector of their own."""
    rebuilt = await fictional_world(world.content)
    view = await rebuilt.propose(
        [
            ReplaceItem(
                rebuilt.items["label list"], LABELS.model_copy(update={"description": "Changed."})
            )
        ]
    )
    connector = ConnectorId.generate()
    world.identity.connectors[connector] = AUTHOR
    return rebuilt, view, connector


async def _record(world: World, view: ChangeSetView) -> MaintainedRebuild:
    found = await world.threads.storage.maintained_rebuilds.find(
        view.record.change_set_id, view.diff.head
    )
    assert found is not None
    return found


async def _finished(world: World, start: object) -> None:
    thread_id = ThreadId.parse(str(at(start, "thread_id")))
    key = turn_finished_key(TurnId.parse(str(at(start, "turn_id"))))

    async def read() -> object | None:
        return await world.threads.storage.entries.find_by_key(thread_id, key)

    await wait_until(read, "the rebuild turn's result entry")


async def _head(world: World, view: ChangeSetView) -> GitObjectId:
    return (
        await world.content.project_change_sets.change_set_view(view.record.change_set_id)
    ).diff.head


async def test_a_change_that_moves_what_an_item_reads_rebuilds_it_by_itself_once(
    world: World,
) -> None:
    _, view, connector = await _changed(world)
    rebuilds = world.threads.maintained_rebuilds

    await rebuilds.sweep()
    waiting = await _record(world, view)
    assert (waiting.state, waiting.host) == (RebuildState.WAITING_FOR_HOST, AUTHOR)

    async with connected(world, connector_id=connector, features=[TOOL_RUNS]) as socket:
        await rebuilds.sweep()
        await socket.wait_for("turn.start")
        await rebuilds.sweep()
        await world.restarted().maintained_rebuilds.sweep()
        (message,) = socket.of_type("turn.start")
        start = at(message, "payload")
        assert at(request_of(start), "parameters") == {"language": "de"}, "the declared ones"
        loaded = await world.threads.runner.load(ThreadId.parse(str(at(start, "thread_id"))))
        assert loaded.view.bindings.content_version == str(
            CollectionVersionRef(view.record.collection_id, view.diff.head)
        )
        await finish_run(socket, start, {"guideline": _guideline(BUILT_TEXT)})
        await _finished(world, start)
        await rebuilds.sweep()

    record = await _record(world, view)
    assert record.state is RebuildState.COMMITTED
    head = await _head(world, view)
    assert head != view.diff.head
    at_head = await world.content.maintained_items.at(
        CollectionVersionRef(view.record.collection_id, head)
    )
    (verdict,) = at_head.verdicts
    assert verdict.state is MaintainedState.FRESH
    assert verdict.current is not None
    built = await world.content.process_items.open_artifact(verdict.current)
    assert (built.name, built.content) == ("Fictional guideline", BUILT_TEXT)
    assert await world.content.maintained_items.rebuild_due(view.record.change_set_id) is None


async def test_a_head_that_moves_while_its_rebuild_runs_cancels_it_and_rebuilds_the_new_head(
    world: World,
) -> None:
    rebuilt, view, connector = await _changed(world)
    rebuilds = world.threads.maintained_rebuilds

    async with connected(world, connector_id=connector, features=[TOOL_RUNS]) as socket:
        await rebuilds.sweep()
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")
        moved = await _moved(world, rebuilt, view)
        await rebuilds.sweep()
        await socket.wait_for("turn.cancel")
        cancelled = {at(cancel, "payload", "turn_id") for cancel in socket.of_type("turn.cancel")}
        assert cancelled == {at(first, "turn_id")}
        await socket.wait_for("turn.start", count=2)
        second = at(socket.of_type("turn.start")[1], "payload")
        assert at(second, "thread_id") != at(first, "thread_id")

        # The connector's result for the old head arrives anyway; it is never committed.
        await finish_run(socket, first, {"guideline": _guideline("# Old head")})
        await _finished(world, first)
        await rebuilds.sweep()

    assert (await _record(world, view)).state is RebuildState.SUPERSEDED
    assert (await _record(world, moved)).state is RebuildState.RUNNING
    assert await _head(world, view) == moved.diff.head


async def test_a_turn_requested_before_a_stop_is_cancelled_when_the_head_moves(
    world: World,
) -> None:
    """Spec: R-INV-2, R-INV-3; Sol round 1, S2. A stop between a turn's request and its
    record leaves the record without the turn; the Thread's log still names it, so a head
    that moves cancels it. The runner keeps nothing between sweeps, so the record as a stop
    leaves it is the witness; the sweep runs where the connector is connected, as after a
    restart its connector reconnects (a cancel recorded elsewhere is sent on reconnect)."""
    rebuilt, view, connector = await _changed(world)

    async with connected(world, connector_id=connector, features=[TOOL_RUNS]) as socket:
        await world.threads.maintained_rebuilds.sweep()
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")
        record = await _record(world, view)
        (item,) = record.items
        forgotten = record.with_item(replace(item, state=ItemRebuildState.PENDING, turn_id=None))
        stored = world.threads.storage.maintained_rebuilds
        assert await stored.replace(replace(forgotten, revision=record.revision + 1))
        await _moved(world, rebuilt, view)
        await world.threads.maintained_rebuilds.sweep()
        await socket.wait_for("turn.cancel")
        cancelled = {at(cancel, "payload", "turn_id") for cancel in socket.of_type("turn.cancel")}

    assert at(first, "turn_id") in cancelled
    assert (await _record(world, view)).state is RebuildState.SUPERSEDED


async def _moved(world: World, rebuilt: Rebuilt, view: ChangeSetView) -> ChangeSetView:
    """A person's commit that moves the change set's head and what its item is built from."""
    return await world.content.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[
            ReplaceItem(
                rebuilt.items["properties"],
                properties_artifact("http://www.w3.org/2000/01/rdf-schema#comment"),
            )
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


async def test_a_turn_the_hosts_pc_refuses_fails_the_rebuild_with_its_reason(
    world: World,
) -> None:
    _, view, connector = await _changed(world)
    rebuilds = world.threads.maintained_rebuilds

    async with connected(world, connector_id=connector, features=[TOOL_RUNS]) as socket:
        await rebuilds.sweep()
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        _refuse(socket, start, "item_tools_denied")
        await _finished(world, start)
        await rebuilds.sweep()
        await rebuilds.sweep()
        assert len(socket.of_type("turn.start")) == 1, "a failed rebuild is not run again"

    record = await _record(world, view)
    assert record.state is RebuildState.FAILED
    assert record.problem is not None
    assert record.problem.code == "item_tools_denied"
    assert await _head(world, view) == view.diff.head


async def test_rebuild_on_my_pc_moves_a_rebuild_its_hosts_pc_was_not_sent_to_the_callers_pc(
    world: World,
) -> None:
    """Spec: R-INV-5 (package 2 plan): "Rebuild on my PC" makes the caller the host, on their
    online connector; it first cancels a turn the old host's PC was not sent; a turn already
    sent may have run, so it is not moved."""
    _, view, connector = await _changed(world)
    rebuilds = world.threads.maintained_rebuilds
    change_set = view.record.change_set_id

    async with connected(world, connector_id=connector, features=[TOOL_RUNS]) as author_pc:
        await rebuilds.sweep()
        await author_pc.wait_for("turn.start")
        first = at(author_pc.of_type("turn.start")[0], "payload")
        with pytest.raises(DmwError) as sent:
            await rebuilds.rebuild_here(change_set, actor=world.host)
        assert sent.value.code is ErrorCode.THREAD_BUSY, "a sent turn is not moved"
        busy = {"reason": "rebuild_running", "thread_id": at(first, "thread_id")}
        assert dict(sent.value.details) == busy, "it names the Run and no turn"
        _refuse(author_pc, first, "connector_busy", retriable=True)  # queued again, never run
        await author_pc.until_handled()
        # The Run was handed over meanwhile and is saved: the record's host cancels nothing there.
        await world.threads.hosting.detach(ThreadId.parse(str(busy["thread_id"])), AUTHOR)
        record, stored = await _record(world, view), world.threads.storage.maintained_rebuilds
        away = replace(record, host=UserId.generate(), revision=record.revision + 1)
        assert await stored.replace(away)
        with pytest.raises(DmwError) as elsewhere:
            await rebuilds.rebuild_here(change_set, actor=world.host)
        assert (elsewhere.value.code, dict(elsewhere.value.details)) == (sent.value.code, busy)
        assert await stored.replace(replace(record, revision=away.revision + 1))
        moved = await rebuilds.rebuild_here(change_set, actor=world.host)

    assert (moved.host, moved.attempt) == (world.host, 2)
    old = await world.threads.storage.turns.find(TurnId.parse(str(at(first, "turn_id"))))
    assert old is not None
    assert old.state is TurnState.CANCELLED
    async with connected(world, features=[TOOL_RUNS]) as my_pc:
        await rebuilds.sweep()
        await my_pc.wait_for("turn.start")
        second = at(my_pc.of_type("turn.start")[0], "payload")
    assert at(second, "thread_id") != at(first, "thread_id")
    record = await _record(world, view)
    assert (record.host, record.state) == (world.host, RebuildState.RUNNING)


def _refuse(
    socket: FakeConnectorSocket, start: object, code: str, *, retriable: bool = False
) -> None:
    turn_id = str(at(start, "turn_id"))
    socket.push(
        "turn.rejected",
        {
            "turn_id": turn_id,
            "attempt": at(start, "attempt"),
            "retriable": retriable,
            "problem": {
                "type": f"urn:dmw:error:{code}",
                "title": code,
                "status": 503 if retriable else 403,
                "detail": "This PC cannot run it now.",
                "instance": f"urn:dmw:connector-message:{turn_id}",
                "code": code,
                "request_id": turn_id,
                "details": {},
            },
        },
    )
