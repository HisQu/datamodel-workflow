"""Pure historical context selection, ceilings and optional hash compatibility."""

from dataclasses import replace
import pytest
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.pipeline.context import prepare
from datamodel_workflow.pipeline.context_reuse import (
    RecordedContext,
    ContextCeilings,
    require_context_ceilings,
    require_context_selection,
    recorded_context_values,
)
from datamodel_workflow.pipeline.models import PrepareCommand
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import prepared, source_document


async def selected_context():
    value = await prepared(REGISTRY, name="annotation")
    reference = ArtifactRef(kind="annotations", producer_id="annotate", sha256="a" * 64)
    return RecordedContext(
        reference, value.snapshot, value.documents, value.steps[0].context, None
    ), value


@pytest.mark.asyncio
async def test_omitted_context_selector_preserves_legacy_input_hash():
    original = await prepared(REGISTRY, name="annotation")

    def provider(value):
        async def provide(request):
            return value

        return provide

    value = await prepare(
        original.recipe,
        original.documents,
        {},
        original.automation,
        original.scope,
        original.snapshot,
        original.selection,
        original.limits,
        {name: provider(value) for name, value in original.steps[0].context.items()},
        registry=REGISTRY,
        context_reference=None,
    )
    assert value.input_sha256 == original.input_sha256
    assert "context_reference" not in value.model_dump(mode="json")
    assert "context_reference" not in PrepareCommand(recipe_id="annotation").model_dump(
        mode="json"
    )


@pytest.mark.asyncio
async def test_recorded_selection_rejects_conflicting_materials_and_missing_context():
    selected, original = await selected_context()
    with pytest.raises(InvalidRequest) as failure:
        require_context_selection(
            selected,
            document_ids=(),
            linked=(),
            choice=None,
            materials={"other": source_document("other").document},
        )
    assert failure.value.code == "pipeline.context_materials"
    with pytest.raises(InvalidRequest) as failure:
        replace(selected, values={}).value("ontology")
    assert failure.value.code == "pipeline.context_unavailable"
    with pytest.raises(InvalidRequest) as failure:
        require_context_selection(
            selected,
            document_ids=(),
            linked=(source_document("other").document,),
            choice=None,
            materials={},
        )
    assert failure.value.code == "pipeline.context_sources"
    assert selected.documents == original.documents


@pytest.mark.asyncio
async def test_recorded_prefix_prefers_nearest_facts_and_merges_discovered_sources_once():
    selected, _original = await selected_context()
    material = source_document("material")
    sources = selected.sources.model_copy(update={"materials": (material,)})
    values = recorded_context_values(
        (
            {**selected.values, "guidelines": {"text": "earlier"}},
            {
                "sources": sources.model_dump(mode="json"),
                "guidelines": {"text": "nearest"},
            },
            {"ontology": selected.values["ontology"]},
        ),
        (material,),
    )
    assert values["guidelines"] == {"text": "nearest"}
    assert replace(selected, values=values).sources.materials == (material,)
    assert "instruction" not in values


@pytest.mark.asyncio
async def test_missing_unused_evidence_context_does_not_skip_source_ceilings():
    selected, _original = await selected_context()
    selected = replace(selected, values={"ontology": selected.values["ontology"]})
    ontology = selected.ontology
    ceilings = ContextCeilings(
        20, 100000, 12000, False, ontology.edit, None, ontology.base.policy
    )
    require_context_ceilings(selected, ceilings)
    with pytest.raises(InvalidRequest) as failure:
        require_context_ceilings(selected, replace(ceilings, max_documents=0))
    assert failure.value.code == "pipeline.context_limits"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "limit",
    [
        "max_documents",
        "max_characters",
        "context_tokens",
        "interpretation_allowed",
        "edit",
        "search",
        "validation",
    ],
)
async def test_recorded_context_rejects_current_ceiling_changes(limit):
    selected, _original = await selected_context()
    search = CorpusSearchPolicy()
    ontology = selected.ontology.model_copy(
        update={"tool_context_budget": 1000, "corpus_search_policy": search}
    )
    policy = {**selected.value("policy"), "interpretation_allowed": True}
    selected = replace(
        selected,
        values={
            **selected.values,
            "ontology": ontology.model_dump(mode="json"),
            "policy": policy,
        },
    )
    ceilings = ContextCeilings(
        20, 100000, 12000, True, ontology.edit, search, ontology.base.policy
    )
    changes = {
        "max_documents": 0,
        "max_characters": 4,
        "context_tokens": 500,
        "interpretation_allowed": False,
        "edit": ontology.edit.model_copy(update={"owned_namespaces": ()}),
        "search": None,
        "validation": replace(ontology.base.policy, max_seconds=0.1),
    }
    with pytest.raises(InvalidRequest) as failure:
        require_context_ceilings(selected, replace(ceilings, **{limit: changes[limit]}))
    assert failure.value.code == {
        "interpretation_allowed": "pipeline.context_policy",
        "edit": "pipeline.context_ownership",
        "search": "pipeline.context_policy",
    }.get(limit, "pipeline.context_limits")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "requirement", ("require_reviewed", "require_shapes", "require_robot")
)
@pytest.mark.parametrize(
    "original_required,current_required", ((False, True), (True, False), (True, True))
)
async def test_historical_checker_meets_current_required_checks_without_rewriting(
    requirement, original_required, current_required
):
    selected, _original = await selected_context()
    ontology = selected.ontology
    original = replace(ontology.base.policy, **{requirement: original_required})
    current = replace(ontology.base.policy, **{requirement: current_required})
    selected = replace(
        selected,
        values={
            **selected.values,
            "ontology": ontology.model_copy(
                update={"base": replace(ontology.base, policy=original)}
            ).model_dump(mode="json"),
        },
    )
    ceilings = ContextCeilings(20, 100000, 12000, False, ontology.edit, None, current)
    if current_required and not original_required:
        with pytest.raises(InvalidRequest) as failure:
            require_context_ceilings(selected, ceilings)
        assert failure.value.code == "pipeline.context_policy"
    else:
        require_context_ceilings(selected, ceilings)
        assert selected.ontology.base.policy == original


@pytest.mark.asyncio
@pytest.mark.parametrize("scope", ("segment", "corpus"))
async def test_historical_checker_requires_same_applicable_question_scope(scope):
    selected, _original = await selected_context()
    ontology = selected.ontology
    current = replace(ontology.base.policy, scope=scope)
    ceilings = ContextCeilings(20, 100000, 12000, False, ontology.edit, None, current)
    with pytest.raises(InvalidRequest) as failure:
        require_context_ceilings(selected, ceilings)
    assert failure.value.code == "pipeline.context_policy"
