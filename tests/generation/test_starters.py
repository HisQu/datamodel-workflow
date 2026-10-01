"""Starter recipes assemble pinned instructions without a second runner."""

import yaml

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.generation.pipelines import resolve_installed_pipeline
from datamodel_workflow.generation.prompts import (
    PromptSource,
    bundled_annotation_prompt,
    bundled_modelling_prompt,
    parse_prompt_set,
)
from datamodel_workflow.generation.starters import build_starters
from tests.support.modelling import source_document


def _source(commit: str, path: str) -> PromptSource:
    return PromptSource(
        repository="HisQu/Prompts", commit_sha=commit * 40, path=path, scope="default"
    )


def test_starters_reuse_pinned_sections_tools_and_typed_handoff() -> None:
    annotation_text = bundled_annotation_prompt()
    modelling = yaml.safe_load(bundled_modelling_prompt())
    modelling["stages"][1]["tools"] = ["term_search"]
    directive = (
        "Preserve the petition-versus-grant distinction in every proposed assertion."
    )
    modelling["stages"][1]["messages"][0]["template"] += "\n" + directive
    modelling_text = yaml.safe_dump(modelling, allow_unicode=True)
    annotation_source = _source("a", "ner.yaml")
    modelling_source = _source("b", "opa.yaml")
    ner_opa, modern, cqs, tbox, abox, shacl, verification, assessment = build_starters(
        modelling_source,
        modelling_text,
        (annotation_source, annotation_text),
    )

    assert [stage.parser for stage in ner_opa.prompt_set.stages] == [
        "annotation",
        "plan",
        "model",
    ]
    annotation, plan, model = ner_opa.prompt_set.stages
    assert (
        annotation.messages[0]
        == parse_prompt_set(annotation_text).stages[0].messages[0]
    )
    assert [message.role for message in annotation.messages] == [
        "system",
        "system",
        "user",
    ]
    assert "{workflow_context}" in annotation.messages[1].template
    assert annotation.messages[-1].template == parse_prompt_set(annotation_text).stages[
        0
    ].messages[1].template.replace(
        "{examples}",
        "{examples.annotation:1}",
    )
    assert "{examples.annotation:1}" in annotation.messages[-1].template
    assert "{examples}" not in annotation.messages[-1].template
    assert plan.inputs == {"annotations": annotation.id}
    assert "{input.annotations}" in plan.messages[-1].template
    assert model.inputs == {"plan": plan.id}
    assert "{input.plan}" in str(model.messages)
    assert "{examples.datamodel:1}" in str(model.messages)
    assert "{examples.datamodel:1}" not in str(plan.messages)
    assert model.tools == ("term_search",)
    assert directive in model.messages[0].template
    assert (
        resolve_installed_pipeline(ner_opa.prompt_set, "datamodel")[-1].parser
        == "model"
    )
    assert ner_opa.id == "rg_ner_opa_v2"
    assert [stage.parser for stage in modern.prompt_set.stages] == [
        "plan",
        "tbox",
        "abox",
        "shacl",
        "model",
    ]
    assert modern.prompt_set.stages[-1].tools == ("term_search",)
    assert directive not in str(modern.prompt_set.stages[-1].messages)
    assert modern.prompt_set.stages[0].messages == plan.messages[:-1]
    assert [(item.role, item.prompt_sha256) for item in ner_opa.components] == [
        ("annotation", utf8_sha256(annotation_text)),
        ("modelling", utf8_sha256(modelling_text)),
    ]
    assert modern.prompt_set.based_on is not None
    assert modern.prompt_set.based_on.display_name == "CQ & SHACL"
    assert cqs.id == "cq_only_v1"
    assert [stage.parser for stage in cqs.prompt_set.stages] == ["cq"]
    assert cqs.components == ()
    assert (
        resolve_installed_pipeline(cqs.prompt_set, "datamodel") == cqs.prompt_set.stages
    )
    assert [item.id for item in (tbox, abox, shacl)] == [
        "tbox_only_v1",
        "abox_only_v1",
        "shacl_only_v1",
    ]
    assert [
        [stage.parser for stage in starter.prompt_set.stages]
        for starter in (tbox, abox, shacl)
    ] == [["tbox"], ["abox"], ["shacl"]]
    assert [stage.parser for stage in verification.prompt_set.stages] == [
        "plan",
        "tbox",
        "abox",
        "shacl",
        "verify_abox",
    ]
    assert verification.prompt_set.stages[-1].messages == ()
    assert verification.prompt_set.stages[-1].tools == ()
    assert [stage.parser for stage in assessment.prompt_set.stages] == [
        "plan",
        "tbox",
        "abox",
        "shacl",
        "verify_abox",
        "ai_review",
    ]
    assert assessment.prompt_set.stages[-1].inputs == {
        "abox": "abox",
        "verification": "verify_abox",
    }
    assert (
        ner_opa.prompt_set.model_dump(mode="json")["based_on"]["components"][0][
            "source"
        ]["commit_sha"]
        == "a" * 40
    )


def test_missing_annotation_still_supplies_modern_starter() -> None:
    starters = build_starters(_source("b", "opa.yaml"), bundled_modelling_prompt())
    assert [starter.id for starter in starters] == [
        "rg_cq_shacl_v1",
        "cq_only_v1",
        "tbox_only_v1",
        "abox_only_v1",
        "shacl_only_v1",
        "rg_cq_shacl_verification_v1",
        "rg_cq_shacl_assessment_v1",
    ]


def test_bundled_modelling_serialization_preserves_typed_plan_binding() -> None:
    original = parse_prompt_set(bundled_modelling_prompt())
    encoded = original.model_dump(mode="json")
    assert encoded["schema_version"] == 2
    assert encoded["stages"][1]["inputs"] == {"plan": "plan"}
    assert "{input.plan}" in encoded["stages"][1]["messages"][1]["template"]


def test_v2_installed_blocks_expand_and_exact_material_survives_starter_copy() -> None:
    reference = source_document("archive", "Old reference.").document
    modelling = yaml.safe_load(bundled_modelling_prompt())
    modelling["blocks"] = {
        **modelling.get("blocks", {}),
        "shared_context": "{intent}\n{sources}",
    }
    modelling["materials"] = {"archive": reference.model_dump(mode="json")}
    plan_user = modelling["stages"][0]["messages"][1]
    plan_user["template"] += "\n{block.shared_context}\n{material.archive}"
    ner = yaml.safe_load(bundled_annotation_prompt())
    ner["blocks"] = {"ner_intent": "{intent}"}
    ner["stages"][0]["messages"][1]["template"] += "\n{block.ner_intent}"

    combined, modern, *_ = build_starters(
        _source("b", "opa.yaml"),
        yaml.safe_dump(modelling),
        (_source("a", "ner.yaml"), yaml.safe_dump(ner)),
    )
    for starter in (combined, modern):
        assert starter.prompt_set.materials == {"archive": reference}
        assert starter.prompt_set.blocks == {}
        assert all(
            "{block." not in message.template
            for stage in starter.prompt_set.stages
            for message in stage.messages
        )
    assert "{intent}\n{sources}" in combined.prompt_set.stages[1].messages[1].template
