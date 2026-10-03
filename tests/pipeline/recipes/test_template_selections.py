"""Template rules and selected bytes become one immutable run contract."""

import json
from copy import deepcopy

import pytest

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.knowledge.examples import (
    AcceptedExampleGroup,
    AcceptedResultRevision,
    Example,
    ExampleSlot,
)
from datamodel_workflow.pipeline.context import render, verify_prepared
from datamodel_workflow.pipeline.models import RecordedRun
from datamodel_workflow.pipeline.recording import verified_recorded_results
from datamodel_workflow.pipeline.recipes import bundled_recipe, load_recipe, resolve
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import SOURCE, prepared, source_document
from tests.support.knowledge import frozen_guidelines


def selected_recipe(template="{examples.reviewed}", **selections):
    recipe = bundled_recipe("annotation", SOURCE)
    first = recipe.steps[0].model_copy(
        update={
            **selections,
            "messages": (
                recipe.steps[0].messages[0].model_copy(update={"template": template}),
            ),
        }
    )
    return recipe.model_copy(update={"steps": (first, *recipe.steps[1:])})


@pytest.mark.parametrize(
    "template,selections,code",
    [
        ("{examples.unknown}", {}, "recipe.example_slot_unknown"),
        (
            "{examples.reviewed:1}",
            {
                "example_slots": {
                    "reviewed": ExampleSlot(result_type="model", max_count=2)
                }
            },
            "recipe.example_slot_count",
        ),
        (
            "{examples.annotations}",
            {
                "example_slots": {
                    "annotations": ExampleSlot(result_type="annotations", max_count=1)
                }
            },
            "recipe.example_slot_reserved",
        ),
        (
            "No examples",
            {
                "example_slots": {
                    "reviewed": ExampleSlot(result_type="model", max_count=1)
                }
            },
            "recipe.selection_unused",
        ),
        ("{ontology.unknown}", {}, "recipe.ontology_part_unknown"),
    ],
)
def test_invalid_selection_markers_fail_during_recipe_resolution(
    template, selections, code
):
    with pytest.raises(InvalidRequest) as rejected:
        resolve(selected_recipe(template, **selections), REGISTRY)
    assert rejected.value.code == code


def test_authored_example_slot_names_have_no_task_alias_meaning():
    recipe = selected_recipe(
        template="{examples.annotation}",
        example_slots={"annotation": ExampleSlot(result_type="model", max_count=1)},
    )
    assert (
        resolve(recipe, REGISTRY)[0].example_slots["annotation"].result_type == "model"
    )


@pytest.mark.parametrize(
    "selection",
    [
        "result_type: model\n        max_count: -1",
        "result_type: model\n        max_count: 1\n        accepted_only: false",
        "result_type: model\n        max_count: 1\n        ontology_revision: latest",
    ],
)
def test_selection_schema_rejects_unknown_policies_and_unpinned_revisions(selection):
    content = f"""id: slot
steps:
  - id: annotate
    kind: annotate
    example_slots:
      reviewed:
        {selection}
    messages:
      - role: user
        template: '{{examples.reviewed}}'
"""
    with pytest.raises(InvalidRequest) as rejected:
        load_recipe(content, SOURCE)
    assert rejected.value.code == "recipe.invalid_yaml"


@pytest.mark.asyncio
async def test_no_slot_recorded_contract_survives_unchanged_serialization():
    frozen = await prepared(REGISTRY, name="annotation")
    payload = RecordedRun(prepared=frozen, checkpoints=()).model_dump(mode="json")
    for step in (
        *payload["prepared"]["recipe"]["steps"],
        *payload["prepared"]["steps"],
    ):
        assert "example_slots" not in step and "ontology_parts" not in step
    restored = RecordedRun.model_validate_json(json.dumps(payload))
    assert restored.model_dump(mode="json") == payload
    assert verified_recorded_results(restored, REGISTRY) == {}


@pytest.mark.asyncio
async def test_slot_bytes_rules_and_identities_survive_source_and_example_changes():
    guidelines = frozen_guidelines()
    rule = ExampleSlot(result_type="model", max_count=1)
    recipe = selected_recipe(example_slots={"reviewed": rule})
    reference = ArtifactRef(producer_id="model", kind="model", sha256="c" * 64)
    candidate = source_document("example")
    base = await prepared(REGISTRY, name="annotation")
    group = AcceptedExampleGroup(
        result_type="model",
        slot_id="reviewed",
        rule=rule,
        ontology_revision_sha256=base.snapshot.closure_sha256,
        guideline_revision_sha256=guidelines.revision_sha256,
        examples=(
            Example(
                document=candidate.document,
                source_text=candidate.text,
                accepted_output={
                    "explanation": "Reviewed person",
                    "tbox": "Exact TBox",
                    "abox": "Exact ABox",
                },
                snapshot_sha256=base.snapshot.closure_sha256,
                score=0.9,
                accepted=AcceptedResultRevision(
                    operation_id="accepted-1",
                    actor_id="owner",
                    run_id="previous",
                    reference=reference,
                    guideline_revision_sha256=guidelines.revision_sha256,
                ),
            ),
        ),
        requested_count=1,
        selection_reason="ranked_accepted_results",
    )
    mutable = {"groups": [group.model_dump(mode="json")]}
    frozen = await prepared(
        REGISTRY,
        name="annotation",
        recipe=recipe,
        extra_context={
            "guidelines": guidelines,
            "examples": mutable,
        },
    )
    before = frozen.model_dump_json()
    mutable["groups"][0]["examples"][0]["accepted_output"]["tbox"] = "Changed later"
    mutable["groups"].clear()
    restored = RecordedRun.model_validate_json(
        RecordedRun(prepared=frozen, checkpoints=()).model_dump_json()
    ).prepared
    verify_prepared(restored)
    assert restored.model_dump_json() == before
    assert "Exact TBox" in render(restored.steps[0], {})[0].content
    stored = restored.steps[0].context["examples"]["groups"][0]
    assert stored["rule"] == rule.model_dump(mode="json")
    assert stored["examples"][0]["accepted"]["reference"] == reference.model_dump(
        mode="json"
    )
    assert stored["examples"][0]["score"] == 0.9
    assert restored.recipe_sha256 != base.recipe_sha256


@pytest.mark.asyncio
async def test_unavailable_guideline_identity_is_not_inferred_for_strict_slots():
    rule = ExampleSlot(result_type="model", max_count=0)
    base = await prepared(REGISTRY, name="annotation")
    recipe = selected_recipe(example_slots={"reviewed": rule})
    group = AcceptedExampleGroup(
        result_type="model",
        slot_id="reviewed",
        rule=rule,
        ontology_revision_sha256=base.snapshot.closure_sha256,
        guideline_revision_sha256="d" * 64,
        examples=(),
        requested_count=0,
        selection_reason="examples_disabled",
    )
    with pytest.raises(InvalidRequest) as rejected:
        await prepared(
            REGISTRY,
            name="annotation",
            recipe=recipe,
            extra_context={
                "examples": {"groups": [group.model_dump(mode="json")]},
            },
        )
    assert rejected.value.code == "pipeline.example_guidelines_unavailable"


@pytest.mark.asyncio
async def test_slot_context_cannot_substitute_another_revision():
    guidelines = frozen_guidelines()
    rule = ExampleSlot(result_type="model", max_count=0)
    base = await prepared(REGISTRY, name="annotation")
    group = AcceptedExampleGroup(
        result_type="model",
        slot_id="reviewed",
        rule=rule,
        ontology_revision_sha256=base.snapshot.closure_sha256,
        guideline_revision_sha256="d" * 64,
        examples=(),
        requested_count=0,
        selection_reason="examples_disabled",
    )
    with pytest.raises(InvalidRequest) as rejected:
        await prepared(
            REGISTRY,
            name="annotation",
            recipe=selected_recipe(example_slots={"reviewed": rule}),
            extra_context={
                "guidelines": guidelines,
                "examples": {"groups": [deepcopy(group.model_dump(mode="json"))]},
            },
        )
    assert rejected.value.code == "pipeline.example_slot_revision"
