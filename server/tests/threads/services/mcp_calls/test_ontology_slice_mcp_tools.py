"""`select_ontology_slice` and `read_ontology_slice`'s walks, end to end at a Thread's bound
version (content D-15, D-19; mcp-endpoint.md, Tools), and question reads in listing order."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.mcp.tools.model import (
    QuestionsInput,
    ReadCompetencyQuestions,
    ReadOntologySlice,
    SearchOntologyTerms,
    SearchTermsInput,
    SelectOntologySlice,
    SelectSliceInput,
    SliceInput,
)
from dmw.content.public.project import CreateItem, Direction, Relation
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.process.test_project_libraries import merged
from tests.support import at, each
from tests.threads.preparation.test_question_rendering import _question
from tests.threads.services.mcp_calls.process_tools_support import EX, tool_context
from tests.threads.services.mcp_calls.test_process_mcp_tools import world

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]
__all__ = ["world"]


async def test_questions_keep_creation_order_across_shards(world: World) -> None:
    """Spec: SOT-10a fix 1: full and limited question reads keep listing order."""
    await merged(
        world.content,
        world.project_id,
        [
            CreateItem(_question(question, expected=None), item_id=ItemId.parse(item_id))
            for item_id, question in (
                ("019a0000-0000-7000-8000-0000000000ff", "First question?"),
                ("019a0000-0001-7000-8000-000000000000", "Second question?"),
            )
        ],
    )
    context, _, _ = await tool_context(world)
    for limit, expected in ((2, ["First question?", "Second question?"]), (1, ["First question?"])):
        result = await ReadCompetencyQuestions().run(context, QuestionsInput(limit=limit))
        assert [
            at(card, "question") for card in each(result.output.model_dump(), "questions")
        ] == expected


async def test_a_passage_selects_its_terms_parents_and_properties(world: World) -> None:
    context, _loaded, _skill = await tool_context(world)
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
    # Spec: PK-1 follow-up: read tools expose a bare blob version for based_on.
    (module,) = output["modules"]
    assert module == {
        "reference": result.references_read[1],
        "version": str(VersionRef.parse(result.references_read[1]).version),
    }
    searched = await SearchOntologyTerms().run(context, SearchTermsInput(query="Monk"))
    assert searched.output.model_dump()["terms"][0]["module"] == module

    with pytest.raises(DmwError) as refused:
        await SelectOntologySlice().run(context, SelectSliceInput())
    assert refused.value.code is ErrorCode.INVALID_VALUE


async def test_a_walk_follows_relations_and_connects_terms(world: World) -> None:
    context, _loaded, _skill = await tool_context(world)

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
    (module,) = by_domain.output.model_dump()["modules"]
    assert module["version"] == str(VersionRef.parse(by_domain.references_read[1]).version)
    assert all(card["module"] == module for card in by_domain.output.model_dump()["terms"])

    connected = await ReadOntologySlice().run(
        context, SliceInput(iris=[f"{EX}Monk", f"{EX}Monastery"], depth=0, connect=True)
    )
    paths = connected.output.model_dump()["paths"]
    assert paths, "Monk, Person, lives in, Monastery"
    assert {edge["relation"] for edge in paths[0]} <= {"subclass_of", "domain", "range"}
