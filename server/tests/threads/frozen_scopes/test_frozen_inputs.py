"""Which of a tool turn's inputs are frozen sources: the one check its sending and its reads share
(`frozen_scopes/service.py`). Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.tool_turn_entries import ToolInputUse, ToolTurnRequestedPayload
from dmw.threads.frozen_scopes.models import FrozenScope
from dmw.threads.frozen_scopes.service import frozen_input
from tests.threads.frozen_scopes.test_source_inputs import _scope_thread, selector
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS
from tests.threads.services.tool_turns.test_tool_turns import _entries

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def test_only_a_scope_the_step_froze_names_its_units(world: World) -> None:
    selected = selector({"corpus": "bound"})
    sources = world.threads.source_inputs
    scope = await sources.freeze(selected, world.bindings)
    value = scope.model_dump(mode="json")
    frozen = ToolInputUse(
        input="units",
        source="selector",
        selector_kind=selected.kind,
        selector_version=selected.version,
        references_read=(),
        input_entry=None,
    )
    given = frozen.model_copy(update={"source": "input", "selector_kind": None})

    named = await sources.unit_references(value, frozen, world.bindings)
    assert named == tuple(unit.unit for unit in await sources.frozen_units(scope))
    assert len(named) == 1
    assert await sources.unit_references(value, given, world.bindings) == ()
    assert await sources.unit_references([{"ref": "x"}], given, world.bindings) == ("x",)


async def test_an_input_is_frozen_by_its_recorded_use_at_the_runs_bindings(world: World) -> None:
    loaded = await _scope_thread(world)
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
    request = next(
        entry.payload
        for entry in await _entries(world, loaded)
        if isinstance(entry.payload, ToolTurnRequestedPayload)
    )

    def used(**changes: object) -> ToolTurnRequestedPayload:
        versions = request.versions_used.model_copy(update=changes)
        return request.model_copy(update={"versions_used": versions})

    def read_by(source: str, kind: str | None) -> ToolTurnRequestedPayload:
        (recorded,) = request.versions_used.inputs
        update = {"source": source, "selector_kind": kind}
        inputs: tuple[ToolInputUse, ...] = (recorded.model_copy(update=update),)
        return used(inputs=inputs)

    assert isinstance(frozen_input(request, "units"), FrozenScope)
    assert frozen_input(read_by("input", None), "units") is None
    assert frozen_input(read_by("input", "source_scope"), "units") is None
    assert frozen_input(read_by("selector", "item"), "units") is None
    assert frozen_input(read_by("selector", "source_version"), "units") is None
    assert frozen_input(used(inputs=()), "units") is None
    for other in (used(corpus_version=None), used(content_version=world.bindings.corpus_version)):
        with pytest.raises(DmwError) as refused:
            frozen_input(other, "units")
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
