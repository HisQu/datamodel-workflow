"""The installed pipeline resolver is consumed by both existing task paths."""

import pytest
import yaml

from src.datamodel_workflow.generation.pipelines import resolve_installed_pipeline
from src.datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
    parse_prompt_set,
)


def test_both_installed_recipes_keep_their_single_order_authority() -> None:
    annotation = parse_prompt_set(bundled_annotation_prompt())
    modelling = parse_prompt_set(bundled_modelling_prompt())
    assert resolve_installed_pipeline(annotation, "annotation") == annotation.stages
    assert resolve_installed_pipeline(modelling, "datamodel") == modelling.stages
    assert [stage.parser for stage in modelling.stages] == ["plan", "model"]


def test_missing_annotation_evidence_fails_resolution() -> None:
    prompt = yaml.safe_load(bundled_annotation_prompt())
    prompt["stages"][0]["messages"][-1]["template"] = (
        prompt["stages"][0]["messages"][-1]["template"].replace(
            "{document.subentries}", "omitted"
        )
    )
    with pytest.raises(ValueError, match="source sections or allowed labels"):
        resolve_installed_pipeline(parse_prompt_set(yaml.safe_dump(prompt)), "annotation")


def test_model_must_consume_plan_output_before_execution() -> None:
    prompt = yaml.safe_load(bundled_modelling_prompt())
    prompt["stages"][1]["messages"][-1]["template"] = (
        prompt["stages"][1]["messages"][-1]["template"].replace(
            "{stage.plan.output}", "omitted"
        )
    )
    with pytest.raises(ValueError, match="consume their proposed questions"):
        resolve_installed_pipeline(parse_prompt_set(yaml.safe_dump(prompt)), "datamodel")


def test_annotation_task_rejects_tool_enabled_recipe() -> None:
    prompt = yaml.safe_load(bundled_annotation_prompt())
    prompt["stages"][0]["tools"] = ["term_lookup"]
    with pytest.raises(ValueError, match="without tools or dependencies"):
        resolve_installed_pipeline(parse_prompt_set(yaml.safe_dump(prompt)), "annotation")


def test_composed_modelling_recipe_uses_installed_annotation_stage_and_explicit_plan_binding() -> None:
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    prompt = yaml.safe_load(bundled_modelling_prompt())
    plan = prompt["stages"][0]
    plan["depends_on"] = [annotation["id"]]
    plan["messages"][-1]["template"] += (
        "\n\nSelected source annotations:\n{stage.annotate.output}"
    )
    prompt["stages"].insert(0, annotation)
    parsed = parse_prompt_set(yaml.safe_dump(prompt))
    assert [stage.parser for stage in resolve_installed_pipeline(parsed, "datamodel")] == [
        "annotation", "plan", "model",
    ]
    plan["messages"][-1]["template"] = plan["messages"][-1]["template"].replace(
        "{stage.annotate.output}", "no annotation binding",
    )
    with pytest.raises(ValueError, match="consume configured source annotations"):
        resolve_installed_pipeline(parse_prompt_set(yaml.safe_dump(prompt)), "datamodel")
