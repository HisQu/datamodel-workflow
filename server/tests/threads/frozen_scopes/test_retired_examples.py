"""An example that uses a term the model has retired since is not a candidate any more
(vector-search.md V-7; Q-OS-5 d, accepted by Johannes, 2026-10-27)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent
from dmw.content.public.project import (
    ExpectedViolation,
    FewShotExampleContent,
    OntologyModuleContent,
)
from dmw.kernel.refs import VersionRef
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


async def test_test_data_that_must_fail_is_never_a_candidate(processes_world: World) -> None:
    # Spec: X-05: test data that must fail is wrong on purpose, so no step learns from it;
    # test data that must conform still teaches.
    world = processes_world
    proposal = Proposal(world)
    await proposal.add(OntologyModuleContent(kind="ontology_module", name="Terms", turtle=MODEL))
    conforming = _example("Lantern", "Lantern").model_copy(update={"expected_violations": ()})
    await proposal.add(conforming)
    await proposal.add(
        _example("Broken lantern", "Lantern").model_copy(
            update={
                "expected_violations": (
                    ExpectedViolation(
                        focus="<urn:fictional:thing>", rule="sh:MinCountConstraintComponent"
                    ),
                )
            }
        )
    )
    version = await proposal.merge()
    bindings = world.bindings.model_copy(update={"content_version": str(version)})

    items = await world.threads.source_inputs.freeze(
        selector({"items": {"kind": "few_shot_example", "filter": {"tags": ["fictional"]}}}),
        bindings,
    )
    page = await world.threads.source_inputs.page(items, offset=0, limit=10)
    texts = await world.threads.source_inputs.texts(items, tuple(u.unit for u in page.units))
    assert [unit.text for unit in texts.units] == ["A fictional lantern."]


async def test_examples_last_changed_before_the_cut_off_drop_out(processes_world: World) -> None:
    """Q-OS-5 a-c: the bindings name one labelled module version; an example counts only if
    its last change was merged at or after it."""
    world = processes_world
    first = Proposal(world)
    module = VersionRef.parse(
        await first.add(OntologyModuleContent(kind="ontology_module", name="Terms", turtle=MODEL))
    )
    await first.add(_example("Before", "Lantern"))
    await first.merge()
    second = Proposal(world)
    await second.replace(
        module.item_id,
        OntologyModuleContent(
            kind="ontology_module",
            name="Terms",
            turtle=MODEL + " <urn:fictional:Candle> a <http://www.w3.org/2002/07/owl#Class> .",
        ),
    )
    await second.add(_example("After", "Lantern"))
    version = await second.merge()
    (label, *_older) = await world.content.version_labels.history(
        version.collection_id, module.item_id, limit=5
    )
    third = Proposal(world)
    await third.add(_bindings(str(module.item_id), str(label.version)))
    bindings = world.bindings.model_copy(update={"content_version": str(await third.merge())})

    items = await world.threads.source_inputs.freeze(
        selector({"items": {"kind": "few_shot_example", "filter": {"tags": ["fictional"]}}}),
        bindings,
    )
    page = await world.threads.source_inputs.page(items, offset=0, limit=10)
    texts = await world.threads.source_inputs.texts(items, tuple(u.unit for u in page.units))
    assert [unit.text for unit in texts.units] == ["A fictional after."]


def _bindings(module: str, version: str) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional bindings",
            "description": "Counts only examples renewed since the second model version.",
            "media_type": "application/json",
            "schema": BINDINGS_SCHEMA,
            "derived_from": [],
            "content": {"example_cut_off": {"module": module, "version": version}},
        }
    )
