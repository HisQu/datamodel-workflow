"""Exact verification and cited assessment contracts for composed draft stages."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.generation.checking import DraftEditScope
from datamodel_workflow.generation.verification import VerificationBindings

from datamodel_workflow.core.errors import InvalidRequest

import json

import pytest
from pydantic import ValidationError
import yaml

from datamodel_workflow.generation.pipelines import (
    resolve_installed_pipeline,
    stage_type_catalogue,
)
from datamodel_workflow.generation.modelling_checks import check_candidate
from datamodel_workflow.generation.prompts import (
    parse_prompt_set,
)
from datamodel_workflow.generation.stages.artifacts import (
    ABoxProposal,
    SHACLProposal,
    TBoxProposal,
)
from datamodel_workflow.generation.stages.assessments import (
    AssessedArtifact,
    parse_assessment,
    validate_assessment_citations,
)
from datamodel_workflow.core.artifacts import artifact_ref
from datamodel_workflow.generation.stages.modelling import ModelProposal, PlanProposal
from datamodel_workflow.generation.verification import VerificationArtifact, verify_abox
from tests.support.modelling import (
    EX,
    artifact_stage,
    model_response,
    modelling_base,
    plan_response,
    source_document,
)


def _bind(stage: dict, **inputs: str) -> dict:
    stage["inputs"] = inputs
    if stage["messages"]:
        stage["messages"][-1]["template"] += "\n" + " ".join(
            f"{{input.{port}}}" for port in inputs
        )
    return stage


def _recipe() -> dict:
    stages = {
        kind: artifact_stage(kind)
        for kind in (
            "tbox",
            "abox",
            "shacl",
            "verify_abox",
            "ai_review",
        )
    }
    return {
        "schema_version": 2,
        "id": "verify_assess",
        "stages": [
            stages["tbox"],
            _bind(stages["abox"], tbox="tbox"),
            _bind(stages["shacl"], tbox="tbox", abox="abox"),
            _bind(stages["verify_abox"], tbox="tbox", abox="abox", shacl="shacl"),
            _bind(stages["ai_review"], abox="abox", verification="verify_abox"),
        ],
    }


def test_verified_assessment_ports_and_deterministic_catalogue() -> None:
    recipe = _recipe()
    parsed = parse_prompt_set(yaml.safe_dump(recipe))
    stages = resolve_installed_pipeline(parsed, "datamodel")
    assert [stage.parser for stage in stages] == [
        "tbox",
        "abox",
        "shacl",
        "verify_abox",
        "ai_review",
    ]
    assert stages[3].messages == () and stages[3].tools == ()
    catalogue = {item["type"]: item for item in stage_type_catalogue()}
    assert catalogue["verify_abox"]["execution_mode"] == "deterministic"
    assert catalogue["verify_abox"]["starter_messages"] == []
    assert catalogue["verify_abox"]["tools"] == []
    assert catalogue["ai_review"]["execution_mode"] == "provider"
    assert catalogue["ai_review"]["starter_messages"]
    assert catalogue["ai_review"]["inputs"][-1]["accepts"] == "verification"

    bad = _recipe()
    bad["stages"][3]["messages"] = [{"role": "user", "template": "Run a check"}]
    with pytest.raises(ValidationError) as failure:
        parse_prompt_set(yaml.safe_dump(bad))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    bad = _recipe()
    bad["stages"][4]["inputs"]["tbox"] = "tbox"
    bad["stages"][4]["messages"][-1]["template"] += " {input.tbox}"
    frozen_state = yaml.safe_dump(bad, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        resolve_installed_pipeline(parse_prompt_set(yaml.safe_dump(bad)), "datamodel")
    assert failure.value.code == ("recipe.assessment_target_count_invalid")
    assert yaml.safe_dump(bad, sort_keys=True) == frozen_state


def test_assessment_verification_must_match_target_and_selected_decision_is_external() -> (
    None
):
    bad = _recipe()
    second = json.loads(json.dumps(bad["stages"][0]))
    second["id"] = "other_tbox"
    bad["stages"].insert(4, second)
    ai = bad["stages"][-1]
    ai["inputs"].pop("abox")
    ai["inputs"]["tbox"] = "other_tbox"
    ai["messages"][-1]["template"] = ai["messages"][-1]["template"].replace(
        "{input.abox}",
        "{input.tbox}",
    )
    frozen_state = yaml.safe_dump(bad, sort_keys=True)
    with pytest.raises(InvalidRequest) as failure:
        resolve_installed_pipeline(parse_prompt_set(yaml.safe_dump(bad)), "datamodel")
    assert failure.value.code == ("recipe.verification_target_mismatch")
    assert yaml.safe_dump(bad, sort_keys=True) == frozen_state

    selected = _recipe()["stages"][-1]
    selected["inputs"] = {"cqs": "prepared.cqs"}
    selected["messages"][-1]["template"] = selected["messages"][-1]["template"].replace(
        "{input.abox} {input.verification}",
        "{input.cqs}",
    )
    resolved = resolve_installed_pipeline(
        parse_prompt_set(
            yaml.safe_dump(
                {
                    "schema_version": 2,
                    "id": "review_selected",
                    "stages": [selected],
                }
            )
        ),
        "datamodel",
    )
    assert resolved[0].depends_on == ()


def test_assessment_citations_need_exact_bound_string_and_no_approval_field() -> None:
    response = json.dumps(
        {
            "summary": "One issue",
            "findings": [
                {
                    "severity": "concern",
                    "observation": "Missing petitioner",
                    "rationale": "The report found a count failure.",
                    "citations": [
                        {
                            "input": "verification",
                            "pointer": "/detail",
                            "quote": "minCount",
                        }
                    ],
                }
            ],
        }
    )
    proposal, issues = parse_assessment(response)
    assert proposal is not None and not issues
    artifact = {"abox": "<urn:p> a <urn:Petition> ."}
    verification = {"detail": "sh:minCount violation"}
    assert not validate_assessment_citations(
        proposal,
        artifact_payload=artifact,
        verification_payload=verification,
    )
    assert validate_assessment_citations(proposal, artifact_payload=artifact)[
        0
    ].code == ("invalid_assessment_citation")
    assert validate_assessment_citations(
        proposal,
        artifact_payload=artifact,
        verification_payload={"detail": "conforms"},
    )
    target = artifact_ref("abox", "abox", artifact)
    assessment = AssessedArtifact(target=target, assessment=proposal)
    assert assessment.target.sha256 == artifact_ref("abox", "abox", artifact).sha256
    assert target.producer_id == "abox"
    selected = artifact_ref("prepared.cqs", "cqs", [{"id": "q1", "question": "What?"}])
    assert selected.producer_id == "prepared.cqs"
    with pytest.raises(ValidationError) as failure:
        artifact_ref("other.source", "cqs", artifact)
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        artifact_ref("prepared.cqs", "abox", artifact)
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        artifact_ref("prepared.annotations", "cqs", artifact)
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    rejected, errors = parse_assessment(
        json.dumps(
            {
                "summary": "Approved",
                "findings": [],
                "approved": True,
            }
        )
    )
    assert rejected is None and errors


def _proposals() -> tuple[TBoxProposal, ABoxProposal, SHACLProposal]:
    model = json.loads(model_response())
    return (
        TBoxProposal(summary=model["summary"], tbox=model["tbox"]),
        ABoxProposal.model_validate_json(
            json.dumps(
                {
                    "summary": model["summary"],
                    "abox": model["abox"],
                    "evidence": model["evidence"],
                }
            )
        ),
        SHACLProposal(summary=model["summary"], shapes=model["shapes"]),
    )


def _verify(shacl: SHACLProposal) -> VerificationArtifact:
    tbox, abox, _ = _proposals()
    return verify_abox(
        tbox,
        abox,
        shacl,
        base=modelling_base(),
        shape_modules=(),
        edit=DraftEditScope(
            target_module_path="own.ttl",
            owned_namespaces=(EX,),
            target_shapes_path="shapes.ttl",
        ),
        bindings=VerificationBindings(
            tbox_stage_id="tbox", abox_stage_id="abox", shacl_stage_id="shacl"
        ),
        bounded_executor=run_bounded,
    )


def test_verification_computes_exact_report_and_does_not_reuse_base_cq_oracle() -> None:
    _, _, shacl = _proposals()
    verified = _verify(shacl)
    assert verified.status == "passed"
    assert verified.current_cq_comparison_status == "unassessed"
    assert verified.contract_report.cqs[0].comparison.status == "skipped"
    assert verified.contract_report.regressions[0].cqs[0].comparison.status == "passed"
    assert (
        verified.contract_report.input_hashes["@candidate_tree"]
        == verified.candidate_tree_sha256
    )
    assert verified.abox.kind == "abox" and verified.shacl.kind == "shacl"
    assert (
        VerificationArtifact.model_validate_json(verified.model_dump_json()) == verified
    )
    assert modelling_base().cqs[0].expected is not None


def test_failed_conformance_is_a_computed_report_and_no_shapes_are_unassessed() -> None:
    _, _, shacl = _proposals()
    failed = _verify(
        SHACLProposal(
            summary="Stronger count",
            shapes=shacl.shapes.replace("sh:minCount 1", "sh:minCount 2"),
        )
    )
    assert failed.status == "failed" and failed.contract_report.report_sha256
    assert failed.contract_report.shacl.status == "failed"
    empty = _verify(SHACLProposal(summary="No constraints", shapes=""))
    assert empty.status == "unassessed"
    assert empty.contract_report.shacl.status == "skipped"
    target_only = _verify(
        SHACLProposal(
            summary="Only a target",
            shapes=shacl.shapes.replace(
                " ; sh:property [ sh:path own:petitioner ; sh:minCount 1 ]",
                "",
            ),
        )
    )
    assert target_only.status == "unassessed"
    assert target_only.contract_report.shacl.status == "passed"
    untargeted = _verify(
        SHACLProposal(
            summary="No matching target",
            shapes=shacl.shapes.replace(
                "sh:targetClass own:Petition",
                "sh:targetSubjectsOf own:Petition",
            ),
        )
    )
    assert untargeted.status == "unassessed"
    assert untargeted.contract_report.shacl.status == "passed"
    deactivated = _verify(
        SHACLProposal(
            summary="Deactivated",
            shapes=shacl.shapes.replace(
                "sh:targetClass own:Petition ;",
                "sh:targetClass own:Petition ; sh:deactivated true ;",
            ),
        )
    )
    assert deactivated.status == "unassessed"
    assert deactivated.contract_report.shacl.status == "passed"
    nested_deactivated = _verify(
        SHACLProposal(
            summary="Nested shape deactivated",
            shapes=shacl.shapes.replace(
                "sh:property [ sh:path",
                "sh:property [ sh:deactivated true ; sh:path",
            ),
        )
    )
    assert nested_deactivated.status == "unassessed"
    assert nested_deactivated.contract_report.shacl.status == "passed"


def test_full_candidate_does_not_apply_base_example_oracle_to_new_abox() -> None:
    base = modelling_base()
    candidate = check_candidate(
        PlanProposal.model_validate_json(plan_response()),
        ModelProposal.model_validate_json(
            model_response(abox="# no current individuals", evidence=[])
        ),
        base=base,
        sources=(source_document("s1", "Alice petitioned."),),
        target_module_id="own",
        edit=DraftEditScope(
            target_module_path="own.ttl",
            owned_namespaces=(EX,),
            target_shapes_path="shapes.ttl",
            target_cqs_path="own-cqs.json",
        ),
        bounded_executor=run_bounded,
    )
    assert candidate.report.valid, candidate.report.issues
    assert candidate.contracts is not None
    assert candidate.contracts.cqs[0].observed_ask is False
    assert candidate.contracts.cqs[0].comparison.status == "skipped"
    assert candidate.contracts.regressions[0].cqs[0].comparison.status == "passed"
    assert base.cqs[0].expected is not None
