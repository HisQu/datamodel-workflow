"""Computed and human producers reuse only facts in their completed frozen prefix."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
from datamodel_workflow.pipeline.context import ContextRequest, prepare
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.runtime.pipeline_context import build_context
from datamodel_workflow.runtime.pipeline_results import PipelineResults
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import EX, SCOPE, SOURCE, prepared
from tests.support.pipeline_recording import recorded_context_settings


async def selected_prefix(monkeypatch, original, ordinal):
    """Exercise reconstruction after the separately tested authority resolution."""
    step = original.steps[ordinal]
    reference = ArtifactRef(
        kind=REGISTRY.get(step.kind).output.name,
        producer_id=step.id,
        sha256="a" * 64,
    )
    recording = SimpleNamespace(
        prepared=original,
        checkpoints=tuple(
            SimpleNamespace(ordinal=index, transcript=())
            for index in range(ordinal + 1)
        ),
    )

    async def allow(*args):
        pass

    results = PipelineResults(SimpleNamespace(), REGISTRY, allow)

    async def checking(selected, scope):
        assert selected == reference and scope == SCOPE
        return recording

    async def lookup(selected, scope):
        assert selected == reference and scope == SCOPE

    monkeypatch.setattr(results, "checking_recorded", checking)
    monkeypatch.setattr(results, "lookup", lookup)
    selected = await results.recorded_context(reference, SCOPE)
    assert results.checking_context(recording) == step.context
    return selected


async def historical_providers(monkeypatch, selected):
    def unexpected(*args, **kwargs):
        pytest.fail("Recorded context must not refresh current facts")

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline_context.get_snapshot_source", unexpected
    )
    return await build_context(
        recorded_context_settings(),
        SCOPE,
        selected.documents,
        validation_policy=selected.ontology.base.policy,
        recorded=selected,
    )


@pytest.mark.asyncio
async def test_verification_context_inherits_completed_facts_with_own_checker_priority(
    monkeypatch,
):
    original = await prepared(REGISTRY, name="cq_shacl")
    ordinal = next(
        index for index, step in enumerate(original.steps) if step.kind == "verify_abox"
    )
    steps = list(original.steps)
    steps[ordinal + 1] = steps[ordinal + 1].model_copy(
        update={"context": {**steps[ordinal + 1].context, "future_only": True}}
    )
    original = original.model_copy(update={"steps": tuple(steps)})
    selected = await selected_prefix(monkeypatch, original, ordinal)
    assert selected.values["ontology"] == original.steps[ordinal].context["ontology"]
    assert (
        selected.values["ontology"] != original.steps[ordinal - 1].context["ontology"]
    )
    for name in ("sources", "guidelines", "policy", "examples"):
        assert selected.values[name] == original.steps[ordinal - 1].context[name]
    assert "instruction" not in selected.values and "future_only" not in selected.values
    snapshot, providers = await historical_providers(monkeypatch, selected)
    recipe = await prepared(REGISTRY, name="annotation")
    reused = await prepare(
        recipe.recipe,
        selected.documents,
        {},
        None,
        SCOPE,
        snapshot,
        recipe.selection,
        recipe.limits,
        providers,
        registry=REGISTRY,
        context_reference=selected.reference,
    )
    assert reused.steps[0].context["ontology"] == selected.values["ontology"]


@pytest.mark.asyncio
async def test_cq_decision_inherits_cq_prefix_without_changing_checker_context(
    monkeypatch,
):
    original = await prepared(REGISTRY, name="cq_shacl")
    recipe = Recipe(
        id="cq-decision",
        source=SOURCE,
        blocks=original.recipe.blocks,
        block_sources=original.recipe.block_sources,
        steps=(
            original.recipe.steps[0],
            RecipeStep(id="decide", kind="decide", inputs={"target": "cq"}),
            RecipeStep(id="review", kind="review", inputs={"target": "decide"}),
        ),
    )
    original = await prepared(REGISTRY, recipe=recipe)
    selected = await selected_prefix(monkeypatch, original, 1)
    assert selected.values["ontology"] == original.steps[1].context["ontology"]
    for name in ("sources", "guidelines", "policy", "examples"):
        assert selected.values[name] == original.steps[0].context[name]
    await historical_providers(monkeypatch, selected)


@pytest.mark.asyncio
async def test_map_can_prepare_again_without_unrecorded_guidelines_or_examples(
    monkeypatch,
):
    mapping = MappingRecipe(
        recipe_id="name",
        revision="review:1",
        subject_namespace=EX,
        class_iri=EX + "Person",
        class_evidence_segment_id="header",
        class_rationale="Reviewed person field",
        fields=(
            MappingField(
                segment_id="header",
                predicate_iri=EX + "name",
                rationale="Keep the exact name",
            ),
        ),
    )
    original = await prepared(REGISTRY, name="map", extra_context={"mapping": mapping})
    selected = await selected_prefix(monkeypatch, original, 0)
    assert "guidelines" not in selected.values and "examples" not in selected.values
    snapshot, providers = await historical_providers(monkeypatch, selected)
    reused = await prepare(
        original.recipe,
        selected.documents,
        original.bound_inputs,
        original.automation,
        SCOPE,
        snapshot,
        original.selection,
        original.limits,
        providers,
        registry=REGISTRY,
        context_reference=selected.reference,
    )
    assert reused.steps[0].context == original.steps[0].context
    request = ContextRequest(
        original.recipe.steps[0], selected.documents, SCOPE, snapshot, {}
    )
    for name in ("guidelines", "examples"):
        with pytest.raises(InvalidRequest) as failure:
            await providers[name](request)
        assert failure.value.code == "pipeline.context_unavailable"
    _, missing = await historical_providers(
        monkeypatch,
        replace(
            selected, values={k: v for k, v in selected.values.items() if k != "policy"}
        ),
    )
    with pytest.raises(InvalidRequest) as failure:
        await missing["policy"](request)
    assert failure.value.code == "pipeline.context_unavailable"
