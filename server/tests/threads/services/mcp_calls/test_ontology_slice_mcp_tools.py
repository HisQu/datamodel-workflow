"""`select_ontology_slice` and `read_ontology_slice`'s walks, end to end at a Thread's bound
version (content D-15, D-19; mcp-endpoint.md, Tools)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.mcp.tools.model import (
    ReadOntologySlice,
    SelectOntologySlice,
    SelectSliceInput,
    SliceInput,
)
from dmw.content.public.project import Direction, Relation
from dmw.kernel.errors import DmwError, ErrorCode
from tests.threads.services.mcp_calls.test_process_mcp_tools import EX, _context, world

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]
__all__ = ["world"]


async def test_a_passage_selects_its_terms_parents_and_properties(world: World) -> None:
    context, _loaded, _skill = await _context(world)
    version = context.loaded.view.bindings.content_version

    result = await SelectOntologySlice().run(
        context, SelectSliceInput(text="A human, a monk, lived in a monastery.")
    )
    output = result.output.model_dump()
    tiers = {term["iri"]: term["tier"] for term in output["terms"]}
    assert tiers[f"{EX}Person"] == "anchor"  # by its altLabel "Human"
    assert tiers[f"{EX}Monk"] == "anchor"
    assert tiers[f"{EX}Monastery"] == "anchor"
    assert tiers[f"{EX}livesIn"] == "relation"
    assert output["status"] == "complete"
    assert "## Anchors" in output["slice"]
    assert result.references_read[0] == version

    with pytest.raises(DmwError) as refused:
        await SelectOntologySlice().run(context, SelectSliceInput())
    assert refused.value.code is ErrorCode.INVALID_VALUE


async def test_a_walk_follows_relations_and_connects_terms(world: World) -> None:
    context, _loaded, _skill = await _context(world)

    by_domain = await ReadOntologySlice().run(
        context,
        SliceInput(
            iris=[f"{EX}Person"],
            depth=1,
            relations=[Relation.DOMAIN, Relation.RANGE],
            direction=Direction.INCOMING,
        ),
    )
    terms = {card["iri"] for card in by_domain.output.model_dump()["terms"]}
    assert terms == {f"{EX}Person", f"{EX}livesIn"}

    connected = await ReadOntologySlice().run(
        context, SliceInput(iris=[f"{EX}Monk", f"{EX}Monastery"], depth=0, connect=True)
    )
    paths = connected.output.model_dump()["paths"]
    assert paths, "Monk, Person, lives in, Monastery"
    assert {edge["relation"] for edge in paths[0]} <= {"subclass_of", "domain", "range"}
