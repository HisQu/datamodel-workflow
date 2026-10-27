"""An example that uses a term the model has retired since is not a candidate any more
(vector-search.md V-7; Q-OS-5 d, accepted by Johannes, 2026-10-27)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import FewShotExampleContent, OntologyModuleContent
from tests.threads.frozen_scopes.test_source_inputs import selector
from tests.threads.process_support import Proposal

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

MODEL = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
    '<urn:fictional:Lantern> a owl:Class ; rdfs:label "Lantern" . '
    '<urn:fictional:Torch> a owl:Class ; rdfs:label "Torch" ; owl:deprecated true .'
)


def _example(name: str, used: str) -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name=name,
        input_text=f"A fictional {name.lower()}.",
        source=None,
        output_turtle=f"<urn:fictional:thing> a <urn:fictional:{used}> .",
        notes="",
        tags=("fictional",),
    )


async def test_examples_using_a_retired_term_drop_out(processes_world: World) -> None:
    world = processes_world
    proposal = Proposal(world)
    await proposal.add(OntologyModuleContent(kind="ontology_module", name="Terms", turtle=MODEL))
    await proposal.add(_example("Lantern", "Lantern"))
    await proposal.add(_example("Torch", "Torch"))
    version = await proposal.merge()
    bindings = world.bindings.model_copy(update={"content_version": str(version)})

    items = await world.threads.source_inputs.freeze(
        selector({"items": {"kind": "few_shot_example", "filter": {"tags": ["fictional"]}}}),
        bindings,
    )
    page = await world.threads.source_inputs.page(items, offset=0, limit=10)
    texts = await world.threads.source_inputs.texts(items, tuple(u.unit for u in page.units))
    assert [unit.text for unit in texts.units] == ["A fictional lantern."]
