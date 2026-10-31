"""Spec: a tool reads module D's accepted instance data by reference (K-9, P-6; the demo's
D3 F1). `accepted_instance_data` is frozen as one unit per statement, which D gives again when
the running tool's connector reads it, so a document with what RG accepts on it, or far more,
starts its run: the inline bound is never what limits it. The units together are the accepted
graph, and only a connector that reads statement units is sent one. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.ids import TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.protocol.tool_turns import SOURCE_INPUTS_FEATURE, STATEMENT_UNITS_FEATURE
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.knowledge_support import rg_sized
from tests.threads.process_support import TOOL_RUNS
from tests.threads.services.tool_turns.test_html_page_turns import (
    READS_ACCEPTED_DATA,
    _entries,
    _page_workflow,
    _start,
)

if TYPE_CHECKING:
    from dmw.data import AcceptedInstanceData
    from dmw.threads.frozen_scopes.models import FrozenScope
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _frozen(world: World, accepted: AcceptedInstanceData) -> tuple[TurnId, FrozenScope]:
    """A document's page run, started as the connector sees it: the turn and its frozen
    statements, as the connector's read of the input finds them."""
    world.knowledge.accepted = accepted
    pipeline, version = await _page_workflow(world, version=2)
    document = world.bindings.subject
    assert document is not None
    loaded = await _start(world, pipeline, version, subject=document)
    async with connected(world, features=READS_ACCEPTED_DATA) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        turn_id = TurnId.parse(str(at(start, "turn_id")))
        socket.push("turn.accepted", {"turn_id": str(turn_id), "attempt": 1})
        await asyncio.sleep(0.1)
        scope = await world.threads.source_inputs.allowed(
            turn_id, world.connector_id, "instance_data"
        )
    assert world.knowledge.asked_documents == [VersionRef.parse(document)]
    return turn_id, scope


async def _read_as_the_connector(world: World, scope: FrozenScope) -> list[str]:
    """Every unit's body, page by page, as `source_read` gives them."""
    inputs = world.threads.source_inputs
    bodies: list[str] = []
    offset: int | None = 0
    while offset is not None:
        page = await inputs.page(scope, offset=offset, limit=128)
        assert {unit.kind for unit in page.units} <= {"statement"}
        texts = await inputs.texts(scope, tuple(unit.unit for unit in page.units))
        assert len(texts.units) == len(page.units), "one bounded page of bodies"
        bodies += [unit.text for unit in texts.units]
        offset = page.next_offset
    return bodies


def _union(bodies: list[str]) -> str:
    """The bodies' union; lines end at LF only."""
    return "".join(sorted({f"{line}\n" for body in bodies for line in body.split("\n") if line}))


async def test_a_document_with_what_rg_accepted_on_it_starts_its_run(world: World) -> None:
    """The demo's entry: 38 accepted statements, more than the server sends inline."""
    accepted = rg_sized(38)
    inline = world.dmw_settings.threads.tools.maximum_inline_input_bytes
    assert len(accepted.n_triples.encode()) > inline, "more than this server sends inline"

    _turn, scope = await _frozen(world, accepted)

    assert scope.unit_count == 38
    assert _union(await _read_as_the_connector(world, scope)) == accepted.n_triples


async def test_a_result_far_beyond_a_hundred_statements_is_read_whole(world: World) -> None:
    """One result of 250 statements, about 2.5 MB: more than a page of units and more than one
    unit may hold, so it is read in pages of statements, each of them whole."""
    accepted = rg_sized(250)

    _turn, scope = await _frozen(world, accepted)

    assert scope.unit_count == 250
    bodies = await _read_as_the_connector(world, scope)
    assert sorted(bodies) == sorted(statement.n_triples for statement in accepted.statements)
    assert _union(bodies) == accepted.n_triples


async def test_a_connector_that_reads_no_statement_units_is_told_to_update(world: World) -> None:
    world.knowledge.accepted = rg_sized(3)
    pipeline, version = await _page_workflow(world, version=2)
    loaded = await _start(world, pipeline, version, subject=world.bindings.subject)

    async with connected(world, features=[TOOL_RUNS, SOURCE_INPUTS_FEATURE]):
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await asyncio.sleep(0.3)

    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "failed"
    assert finished.problem is not None
    assert finished.problem.code == "tool_runtime_unavailable"
    assert finished.problem.details["reason"] == "connector_outdated"
    assert STATEMENT_UNITS_FEATURE in finished.problem.detail
