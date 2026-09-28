"""Starter recipes assemble pinned instructions without a second runner."""

import yaml

from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.generation.pipelines import resolve_installed_pipeline
from src.datamodel_workflow.generation.prompts import (
    PromptSource, bundled_annotation_prompt, bundled_modelling_prompt,
    parse_prompt_set,
)
from src.datamodel_workflow.generation.starters import build_starters


def _source(commit: str, path: str) -> PromptSource:
    return PromptSource(repository="HisQu/Prompts", commit_sha=commit * 40,
                        path=path, scope="default")


def test_starters_reuse_pinned_sections_tools_and_typed_handoff() -> None:
    annotation_text = bundled_annotation_prompt()
    modelling = yaml.safe_load(bundled_modelling_prompt())
    modelling["stages"][1]["tools"] = ["term_search"]
    modelling_text = yaml.safe_dump(modelling, allow_unicode=True)
    annotation_source = _source("a", "ner.yaml")
    modelling_source = _source("b", "opa.yaml")
    ner_opa, modern, cqs, tbox, abox, shacl, verification, assessment = build_starters(
        modelling_source, modelling_text, (annotation_source, annotation_text),
    )

    assert [stage.parser for stage in ner_opa.prompt_set.stages] == [
        "annotation", "plan", "tbox", "abox", "shacl", "model",
    ]
    annotation, plan, *parts, model = ner_opa.prompt_set.stages
    assert annotation.messages == parse_prompt_set(annotation_text).stages[0].messages
    assert plan.inputs == {"annotations": annotation.id}
    assert "{input.annotations}" in plan.messages[-1].template
    assert model.inputs == {"plan": plan.id, "tbox": parts[0].id,
                            "abox": parts[1].id, "shacl": parts[2].id}
    assert "{input.plan}" in str(model.messages)
    assert model.tools == ("term_search",)
    assert resolve_installed_pipeline(ner_opa.prompt_set, "datamodel")[-1].parser == "model"
    assert [stage.parser for stage in modern.prompt_set.stages] == [
        "plan", "tbox", "abox", "shacl", "model",
    ]
    assert modern.prompt_set.stages[-1].tools == ("term_search",)
    assert [(item.role, item.prompt_sha256) for item in ner_opa.components] == [
        ("annotation", utf8_sha256(annotation_text)),
        ("modelling", utf8_sha256(modelling_text)),
    ]
    assert modern.prompt_set.based_on is not None
    assert modern.prompt_set.based_on.display_name == "CQ & SHACL"
    assert cqs.id == "cq_only_v1"
    assert [stage.parser for stage in cqs.prompt_set.stages] == ["cq"]
    assert cqs.components == ()
    assert resolve_installed_pipeline(cqs.prompt_set, "datamodel") == cqs.prompt_set.stages
    assert [item.id for item in (tbox, abox, shacl)] == [
        "tbox_only_v1", "abox_only_v1", "shacl_only_v1",
    ]
    assert [[stage.parser for stage in starter.prompt_set.stages]
            for starter in (tbox, abox, shacl)] == [["tbox"], ["abox"], ["shacl"]]
    assert [stage.parser for stage in verification.prompt_set.stages] == [
        "plan", "tbox", "abox", "shacl", "verify_abox",
    ]
    assert verification.prompt_set.stages[-1].messages == ()
    assert verification.prompt_set.stages[-1].tools == ()
    assert [stage.parser for stage in assessment.prompt_set.stages] == [
        "plan", "tbox", "abox", "shacl", "verify_abox", "ai_review",
    ]
    assert assessment.prompt_set.stages[-1].inputs == {
        "abox": "abox", "verification": "verify_abox",
    }
    assert ner_opa.prompt_set.model_dump(mode="json")["based_on"]["components"][0]["source"]["commit_sha"] == "a" * 40


def test_missing_annotation_still_supplies_modern_starter() -> None:
    starters = build_starters(_source("b", "opa.yaml"), bundled_modelling_prompt())
    assert [starter.id for starter in starters] == [
        "rg_cq_shacl_v1", "cq_only_v1", "tbox_only_v1", "abox_only_v1", "shacl_only_v1",
        "rg_cq_shacl_verification_v1", "rg_cq_shacl_assessment_v1",
    ]


def test_older_prompt_serialization_omits_descriptive_based_on() -> None:
    original = parse_prompt_set(bundled_modelling_prompt())
    assert "based_on" not in original.model_dump(mode="json")
