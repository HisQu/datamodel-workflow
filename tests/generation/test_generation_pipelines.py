"""The installed pipeline resolver is consumed by both existing task paths."""

from datamodel_workflow.core.errors import InvalidRequest

import json

import pytest
from pydantic import ValidationError
import yaml

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.modelling_inputs import SelectedSourceAnnotation
from datamodel_workflow.generation.modelling_render import (
    initial_modelling_artifacts,
    renderable_modelling_stage_messages,
)
from datamodel_workflow.generation.pipelines import (
    resolve_installed_pipeline,
    stage_type_catalogue,
)
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
    parse_prompt_set,
)
from datamodel_workflow.threads.run_preview import prepared_preview
from tests.support.modelling import (
    SOURCE,
    cq_first_recipe,
    modelling_inputs,
    typed_modelling_recipe,
)


def test_both_installed_recipes_keep_their_single_order_authority() -> None:
    annotation = parse_prompt_set(bundled_annotation_prompt())
    modelling = parse_prompt_set(bundled_modelling_prompt())
    assert resolve_installed_pipeline(annotation, "annotation") == annotation.stages
    resolved_modelling = resolve_installed_pipeline(modelling, "datamodel")
    assert [stage.id for stage in resolved_modelling] == [
        stage.id for stage in modelling.stages
    ]
    assert [stage.parser for stage in modelling.stages] == ["plan", "model"]
    assert modelling.schema_version == 2
    assert modelling.stages[1].inputs == {"plan": "plan"}


def test_missing_annotation_evidence_fails_resolution() -> None:
    prompt = yaml.safe_load(bundled_annotation_prompt())
    prompt["stages"][0]["messages"][-1]["template"] = prompt["stages"][0]["messages"][
        -1
    ]["template"].replace("{document.subentries}", "omitted")
    frozen_state = yaml.safe_dump(prompt, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        resolve_installed_pipeline(
            parse_prompt_set(yaml.safe_dump(prompt)), "annotation"
        )
    assert failure.value.code == ("recipe.annotation_markers_missing")
    assert yaml.safe_dump(prompt, sort_keys=True) == frozen_state


def test_model_must_consume_plan_output_before_execution() -> None:
    prompt = yaml.safe_load(bundled_modelling_prompt())
    prompt["stages"][1]["messages"][-1]["template"] = prompt["stages"][1]["messages"][
        -1
    ]["template"].replace("{input.plan}", "omitted")
    with pytest.raises(ValidationError) as failure:
        resolve_installed_pipeline(
            parse_prompt_set(yaml.safe_dump(prompt)), "datamodel"
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def test_annotation_task_rejects_tool_enabled_recipe() -> None:
    prompt = yaml.safe_load(bundled_annotation_prompt())
    prompt["stages"][0]["tools"] = ["term_lookup"]
    frozen_state = yaml.safe_dump(prompt, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        resolve_installed_pipeline(
            parse_prompt_set(yaml.safe_dump(prompt)), "annotation"
        )
    assert failure.value.code == ("recipe.single_stage_required")
    assert yaml.safe_dump(prompt, sort_keys=True) == frozen_state


def test_composed_modelling_recipe_uses_installed_annotation_stage_and_explicit_plan_binding() -> (
    None
):
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    prompt = yaml.safe_load(bundled_modelling_prompt())
    plan = prompt["stages"][0]
    plan["inputs"] = {"annotations": annotation["id"]}
    plan["messages"][-1]["template"] += (
        "\n\nSelected source annotations:\n{input.annotations}"
    )
    prompt["stages"].insert(0, annotation)
    parsed = parse_prompt_set(yaml.safe_dump(prompt))
    assert [
        stage.parser for stage in resolve_installed_pipeline(parsed, "datamodel")
    ] == [
        "annotation",
        "plan",
        "model",
    ]
    plan["messages"][-1]["template"] = plan["messages"][-1]["template"].replace(
        "{input.annotations}",
        "no annotation binding",
    )
    with pytest.raises(ValidationError) as failure:
        resolve_installed_pipeline(
            parse_prompt_set(yaml.safe_dump(prompt)), "datamodel"
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def _typed_replanning_recipe() -> dict:
    prompt = yaml.safe_load(bundled_modelling_prompt())
    first_plan, first_model = prompt["stages"]
    revised_plan = yaml.safe_load(yaml.safe_dump(first_plan))
    revised_plan["id"] = "replan"
    revised_plan["inputs"] = {"prior_model": "turtle"}
    revised_plan["messages"][-1]["template"] += "\nPrior model:\n{input.prior_model}"
    final_model = yaml.safe_load(yaml.safe_dump(first_model))
    final_model["id"] = "final_model"
    final_model["inputs"] = {"plan": "replan", "prior_model": "turtle"}
    final_model["messages"][-1]["template"] += "\nPrior model:\n{input.prior_model}"
    prompt["stages"] += [revised_plan, final_model]
    return prompt


def test_cq_first_recipe_has_separate_typed_question_artifact() -> None:
    stages = resolve_installed_pipeline(
        parse_prompt_set(yaml.safe_dump(cq_first_recipe())),
        "datamodel",
    )
    assert [stage.parser for stage in stages] == ["cq", "plan", "model"]
    assert [stage.depends_on for stage in stages] == [(), ("questions",), ("plan",)]
    catalogue = {item["type"]: item for item in stage_type_catalogue()}
    assert catalogue["cq"]["output"] == "cqs"
    assert {port["name"]: port["accepts"] for port in catalogue["plan"]["inputs"]}[
        "cqs"
    ] == "cqs"
    starter = cq_first_recipe()
    starter["stages"][0]["messages"] = catalogue["cq"]["starter_messages"]
    resolve_installed_pipeline(parse_prompt_set(yaml.safe_dump(starter)), "datamodel")


def test_cq_binding_rejects_wrong_artifact_and_unrendered_input() -> None:
    wrong = cq_first_recipe()
    wrong["stages"][1]["inputs"]["cqs"] = "plan"
    with pytest.raises(ValidationError) as failure:
        parse_prompt_set(yaml.safe_dump(wrong))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    missing = cq_first_recipe()
    missing["stages"][1]["messages"][-1]["template"] = missing["stages"][1]["messages"][
        -1
    ]["template"].replace(
        "{input.cqs}",
        "unbound questions",
    )
    with pytest.raises(ValidationError) as failure:
        parse_prompt_set(yaml.safe_dump(missing))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def test_selected_saved_cqs_are_a_typed_external_plan_source() -> None:
    recipe = cq_first_recipe()
    recipe["stages"].pop(0)
    recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    parsed = parse_prompt_set(yaml.safe_dump(recipe))
    stages = resolve_installed_pipeline(parsed, "datamodel")
    assert stages[0].depends_on == ()
    assert stage_type_catalogue()[1]["inputs"][1]["external_sources"] == [
        {"id": "prepared.cqs", "label": "Selected CQ decision"},
    ]
    recipe["stages"][1]["inputs"]["plan"] = "prepared.cqs"
    with pytest.raises(ValidationError) as failure:
        parse_prompt_set(yaml.safe_dump(recipe))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def test_accepted_source_annotations_use_existing_typed_annotations_port() -> None:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    plan, _model = recipe["stages"]
    plan["inputs"] = {"annotations": "prepared.annotations"}
    plan["messages"][-1]["template"] += "\nSelected: {input.annotations}"
    parsed = parse_prompt_set(yaml.safe_dump(recipe))
    stages = resolve_installed_pipeline(parsed, "datamodel")
    assert stages[0].depends_on == ()
    plan_ports = {port["name"]: port for port in stage_type_catalogue()[1]["inputs"]}
    assert plan_ports["annotations"]["external_sources"] == [
        {
            "id": "prepared.annotations",
            "label": "Selected accepted annotations",
        }
    ]
    plan["messages"][-1]["template"] = plan["messages"][-1]["template"].replace(
        "{input.annotations}",
        "unbound",
    )
    with pytest.raises(ValidationError) as failure:
        parse_prompt_set(yaml.safe_dump(recipe))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def test_selected_source_annotation_is_frozen_and_rendered_without_annotation_stage() -> (
    None
):
    inputs = modelling_inputs()
    recipe = yaml.safe_load(typed_modelling_recipe())
    recipe["stages"][0]["inputs"] = {"annotations": "prepared.annotations"}
    recipe["stages"][0]["messages"][-1]["template"] += (
        "\nSelected source annotations: {input.annotations}"
    )
    selected = []
    for source in inputs.evidence.sources:
        content = {
            "draft": {"header": [], "subentries": []},
            "report": {"valid": True, "issues": []},
            "section_spans": [[0, len(source.text)]],
        }
        selected.append(
            SelectedSourceAnnotation.model_validate_json(
                json.dumps(
                    {
                        "source_id": source.source_id,
                        "document": source.document.model_dump(mode="json"),
                        "snapshot_sha256": inputs.scope.snapshot.closure_sha256,
                        "accepted_revision": 2,
                        "content_sha256": json_sha256(content),
                        **content,
                    }
                )
            )
        )
    frozen = inputs.model_copy(
        update={
            "reuse": inputs.reuse.model_copy(
                update={"selected_annotations": tuple(selected)}
            ),
            "context": inputs.context.model_copy(
                update={"guidelines": "### Kategorie: Names\n#### Label: Person"}
            ),
        }
    )
    prepared = prepare_modelling(
        frozen,
        prompt_yaml=yaml.safe_dump(recipe),
        source=SOURCE,
    )
    expected = [
        {
            "source_id": item.source_id,
            "document": item.document.model_dump(mode="json"),
            "annotation": item.draft.model_dump(mode="json"),
        }
        for item in selected
    ]
    assert (
        initial_modelling_artifacts(prepared.inputs)["prepared.annotations"] == expected
    )
    first = renderable_modelling_stage_messages(prepared)[0]
    assert first[0] == "plan"
    assert json.dumps(expected, ensure_ascii=False) in first[2][-1].content
    preview = prepared_preview(prepared)
    assert [item.accepted_revision for item in preview.selected_annotations] == [2, 2]
    assert "selected_annotations" not in modelling_inputs().reuse.model_dump(
        mode="json"
    )


def test_typed_replanning_uses_exact_producers_and_derived_dependencies() -> None:
    prompt = parse_prompt_set(yaml.safe_dump(_typed_replanning_recipe()))
    stages = resolve_installed_pipeline(prompt, "datamodel")
    assert [stage.parser for stage in stages] == ["plan", "model", "plan", "model"]
    assert [stage.depends_on for stage in stages] == [
        (),
        ("plan",),
        ("turtle",),
        ("replan", "turtle"),
    ]
    assert (
        prompt.stages[3].depends_on == ()
    )  # source YAML has no second dependency graph
    assert stage_type_catalogue()[2]["inputs"][0] == {
        "name": "plan",
        "accepts": "plan",
        "required": True,
        "saved_artifact": True,
    }


def test_typed_annotation_binding_selects_named_aggregate() -> None:
    prompt = _typed_replanning_recipe()
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    second = yaml.safe_load(yaml.safe_dump(annotation))
    second["id"] = "annotate_again"
    prompt["stages"] = [annotation, second, *prompt["stages"]]
    first_plan = prompt["stages"][2]
    first_plan["inputs"] = {"annotations": "annotate"}
    first_plan["messages"][-1]["template"] += "\nAnnotations:\n{input.annotations}"
    revised_plan = prompt["stages"][4]
    revised_plan["inputs"]["annotations"] = "annotate_again"
    revised_plan["messages"][-1]["template"] += (
        "\nRevised annotations:\n{input.annotations}"
    )
    stages = resolve_installed_pipeline(
        parse_prompt_set(yaml.safe_dump(prompt)), "datamodel"
    )
    assert stages[2].depends_on == ("annotate",)
    assert set(stages[4].depends_on) == {"turtle", "annotate_again"}


def test_typed_recipe_rejects_paid_orphans_before_execution() -> None:
    prompt = _typed_replanning_recipe()
    extra = yaml.safe_load(yaml.safe_dump(prompt["stages"][1]))
    extra["id"] = "unused_model"
    prompt["stages"].insert(-1, extra)
    frozen_state = yaml.safe_dump(prompt, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        resolve_installed_pipeline(
            parse_prompt_set(yaml.safe_dump(prompt)), "datamodel"
        )
    assert failure.value.code == ("recipe.stage_not_consumed")
    assert yaml.safe_dump(prompt, sort_keys=True) == frozen_state

    prompt = _typed_replanning_recipe()
    extra = yaml.safe_load(yaml.safe_dump(prompt["stages"][1]))
    extra["id"] = "unused_tbox"
    extra["parser"] = extra["validator"] = "tbox"
    extra["inputs"] = {"plan": "plan"}
    prompt["stages"].insert(-1, extra)
    frozen_state = yaml.safe_dump(prompt, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        resolve_installed_pipeline(
            parse_prompt_set(yaml.safe_dump(prompt)), "datamodel"
        )
    assert failure.value.code == ("recipe.stage_not_consumed")
    assert yaml.safe_dump(prompt, sort_keys=True) == frozen_state


def test_typed_branching_accepts_every_consumed_stage() -> None:
    prompt = _typed_replanning_recipe()
    extra = yaml.safe_load(yaml.safe_dump(prompt["stages"][1]))
    extra["id"] = "other_model"
    prompt["stages"].insert(-1, extra)
    final = prompt["stages"][-1]
    final["inputs"]["prior_model"] = "other_model"
    revised_plan = prompt["stages"][2]
    revised_plan["inputs"]["prior_model"] = "turtle"
    stages = resolve_installed_pipeline(
        parse_prompt_set(yaml.safe_dump(prompt)), "datamodel"
    )
    assert set(stages[-1].depends_on) == {"replan", "other_model"}


def test_typed_bindings_reject_wrong_type_unbound_marker_and_forward_reference() -> (
    None
):
    wrong = _typed_replanning_recipe()
    wrong["stages"][1]["inputs"] = {"plan": "turtle"}
    with pytest.raises(ValidationError) as failure:
        parse_prompt_set(yaml.safe_dump(wrong))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }

    wrong_type = _typed_replanning_recipe()
    wrong_type["stages"][2]["inputs"] = {"prior_model": "plan"}
    frozen_state = yaml.safe_dump(wrong_type, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        resolve_installed_pipeline(
            parse_prompt_set(yaml.safe_dump(wrong_type)), "datamodel"
        )
    assert failure.value.code == ("recipe.input_kind_mismatch")
    assert yaml.safe_dump(wrong_type, sort_keys=True) == frozen_state

    unbound = _typed_replanning_recipe()
    unbound["stages"][1]["inputs"] = {}
    with pytest.raises(ValidationError) as failure:
        parse_prompt_set(yaml.safe_dump(unbound))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }

    cycle = _typed_replanning_recipe()
    cycle["stages"][2]["inputs"] = {"prior_model": "final_model"}
    with pytest.raises(ValidationError) as failure:
        parse_prompt_set(yaml.safe_dump(cycle))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
