"""Compare exported held-out Mode A drafts without running a provider or checker."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from scripts.evaluation_baseline import (
    REVIEW_ROLES,
    digest,
    local_evidence_file,
    review_fingerprint,
    validate_manifest,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.generation.modelling import PreparedModellingRun
from datamodel_workflow.generation.modelling_output import ModellingOutput
from datamodel_workflow.generation.modelling_inputs import (
    ResolvedModellingWorkflow,
    prepared_workflow,
)
from datamodel_workflow.generation.pipelines import terminal_model_stage_ids
from datamodel_workflow.validation.models import DatasetCheckReport

GRADES = {"accept_as_is": 0, "minor_edits": 1, "major_edits": 2, "unacceptable": 3}


def _reviewed_study(
    comparison: dict[str, Any], manifest_sha: str
) -> tuple[dict[str, Any], str]:
    study = comparison.get("study")
    if (
        not isinstance(study, dict)
        or study.get("manifest_review_sha256") != manifest_sha
    ):
        raise ValueError("study must pin this reviewed fixture fingerprint")
    pins = study.get("prompt_pins")
    if not isinstance(pins, dict) or set(pins) != {"baseline", "candidate"}:
        raise ValueError("study must pin baseline and candidate prompts")
    for name, pin in pins.items():
        if (
            not isinstance(pin, dict)
            or not all(
                isinstance(pin.get(key), str) and pin[key]
                for key in ("repository", "commit", "path")
            )
            or not isinstance(pin.get("sha256"), str)
            or len(pin["commit"]) != 40
            or any(character not in "0123456789abcdef" for character in pin["commit"])
            or len(pin["sha256"]) != 64
            or any(character not in "0123456789abcdef" for character in pin["sha256"])
        ):
            raise ValueError(
                f"{name} prompt needs exact repository, commit, path and SHA-256"
            )
    fingerprint = review_fingerprint(study)
    approvals = study.get("approvals")
    if not isinstance(approvals, list):
        raise ValueError("study approvals must be an array")
    approved = set()
    for approval in approvals:
        if not isinstance(approval, dict) or approval.get("role") not in REVIEW_ROLES:
            raise ValueError("study approval needs a known reviewer role")
        if (
            not isinstance(approval.get("name"), str)
            or not approval["name"].strip()
            or approval.get("review_sha256") != fingerprint
        ):
            raise ValueError(
                "study approval must name a reviewer and bind the exact study"
            )
        try:
            date.fromisoformat(approval["date"])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("study approval needs an ISO date") from error
        approved.add(approval["role"])
    if approved != set(REVIEW_ROLES):
        raise ValueError("both reviewer perspectives must approve the study pins")
    return pins, fingerprint


def _verify_run_identity(
    prepared: PreparedModellingRun,
    output: ModellingOutput,
    expected: dict[str, Any],
    ontology_commit: str,
    prompt_pin: dict[str, str],
) -> ResolvedModellingWorkflow:
    workflow = prepared_workflow(prepared)
    if (
        output.input_sha256 != prepared.input_sha256
        or output.prompt_sha256 != prepared.prompt_sha256
    ):
        raise ValueError("prepared and output hashes differ")
    if len(prepared.inputs.evidence.sources) != 1:
        raise ValueError("one-document comparison needs exactly one held-out source")
    source = prepared.inputs.evidence.sources[0]
    if (
        source.document.document_id != expected["document_id"]
        or source.document.revision != expected["source"]["revision"]
        or source.document.text_sha256 != expected["source"]["sha256"]
    ):
        raise ValueError(
            "run source identity/revision/hash differs from reviewed fixture"
        )
    if prepared.inputs.instruction.intent != expected["intent"]:
        raise ValueError("run intent differs from reviewed fixture")
    actual_segments = {
        (segment.segment_id, segment.start, segment.end) for segment in source.segments
    }
    expected_segments = {
        (segment["segment_id"], segment["start"], segment["end"])
        for segment in expected["segments"]
    }
    if actual_segments != expected_segments:
        raise ValueError("run segments differ from reviewed fixture")
    prompt_source = prepared.prompt_source
    if (
        prompt_source.repository != prompt_pin["repository"]
        or prompt_source.commit_sha != prompt_pin["commit"]
        or prompt_source.path != prompt_pin["path"]
        or prepared.prompt_sha256 != prompt_pin["sha256"]
    ):
        raise ValueError("run prompt differs from approved study pin")
    if prepared.inputs.scope.snapshot.commit_sha != ontology_commit:
        raise ValueError("run ontology commit differs from reviewed fixture")
    return workflow


def _cq_findings(
    expected: dict[str, Any], contract: DatasetCheckReport | None
) -> list[dict[str, Any]]:
    observed = {item.cq_id: item for item in contract.cqs} if contract else {}
    findings = []
    for cq in expected["expected_cqs"]:
        result = observed.get(cq["cq_id"])
        status = "not_applicable" if cq["outcome"] == "out_of_scope" else "unassessed"
        findings.append(
            {
                "cq_id": cq["cq_id"],
                "expected_outcome": cq["outcome"],
                "checker_execution": result.execution.status
                if result and status != "not_applicable"
                else status,
                "checker_comparison": result.comparison.status
                if result and status != "not_applicable"
                else status,
                "observed_ask": result.observed_ask if result else None,
                "observed_rows": (
                    [
                        {key: asdict(term) for key, term in row.items()}
                        for row in result.observed_rows
                    ]
                    if result and result.observed_rows is not None
                    else None
                ),
                "answer_assessment": "requires_reviewer_comparison",
            }
        )
    return findings


def _reviewed_grades(grades: object, output_hash: str) -> dict[str, dict[str, Any]]:
    if not isinstance(grades, dict):
        raise ValueError("grades must be an object")
    reviewed: dict[str, dict[str, Any]] = {}
    for role in REVIEW_ROLES:
        grade = grades.get(role)
        if grade is None:
            continue
        if (
            not isinstance(grade, dict)
            or grade.get("grade") not in GRADES
            or not isinstance(grade.get("name"), str)
            or not grade["name"].strip()
            or grade.get("output_sha256") != output_hash
            or type(grade.get("cq_answers_reviewed")) is not bool
            or type(grade.get("relevant_terms_reviewed")) is not bool
        ):
            raise ValueError(
                f"{role} grade needs reviewer, grade, output hash and expectation review decisions"
            )
        reviewed[role] = {
            "grade": grade["grade"],
            "cq_answers_reviewed": grade["cq_answers_reviewed"],
            "relevant_terms_reviewed": grade["relevant_terms_reviewed"],
        }
    return reviewed


def _load_run(
    spec: object,
    base: Path,
    expected: dict[str, Any],
    ontology_commit: str,
    prompt_pin: dict[str, str],
) -> dict[str, Any]:
    if not isinstance(spec, dict):
        raise ValueError("run specification is missing")
    prepared = PreparedModellingRun.model_validate_json(
        local_evidence_file(base, spec.get("prepared")).read_bytes(),
    )
    output_bytes = local_evidence_file(base, spec.get("output")).read_bytes()
    output = ModellingOutput.model_validate_json(output_bytes)
    workflow = _verify_run_identity(
        prepared, output, expected, ontology_commit, prompt_pin
    )
    plan_id, model_id = terminal_model_stage_ids(workflow)
    stages = {stage.stage_id: stage for stage in output.stages}
    plan, model = stages.get(plan_id), stages.get(model_id)
    candidate = model.candidate if model is not None else None
    contract = candidate.contract_report if candidate is not None else None
    return {
        "prepared_input_sha256": prepared.input_sha256,
        "output_sha256": digest(output_bytes),
        "provider": prepared.inputs.execution.selection.provider,
        "model": prepared.inputs.execution.selection.model,
        "prompt_source": prepared.prompt_source.model_dump(mode="json"),
        "prompt_sha256": prepared.prompt_sha256,
        "snapshot_sha256": prepared.inputs.scope.snapshot.closure_sha256,
        "context_choice": (
            prepared.inputs.context.context_choice.model_dump(mode="json")
            if prepared.inputs.context.context_choice
            else None
        ),
        "context_identity_sha256": prepared.inputs.context.index_identity_sha256,
        "stage_ids": [stage.stage_id for stage in output.stages],
        "status": output.status,
        "technical_valid": (
            output.status == "proposed"
            and output.report.valid
            and plan is not None
            and plan.report.valid
            and model is not None
            and model.report.valid
            and contract is not None
            and contract.vocabulary.status == "passed"
            and contract.shacl.status == "passed"
        ),
        "checker_report_sha256": contract.report_sha256
        if contract is not None
        else None,
        "expected_cqs": _cq_findings(expected, contract),
        "grades": _reviewed_grades(spec.get("grades", {}), digest(output_bytes)),
    }


def _paired_findings(baseline: dict[str, Any], candidate: dict[str, Any]) -> list[str]:
    findings = []
    for pin in ("provider", "model", "snapshot_sha256"):
        if baseline[pin] != candidate[pin]:
            findings.append(f"paired {pin} differs")
    for label, run in (("baseline", baseline), ("candidate", candidate)):
        if not run["technical_valid"]:
            findings.append(f"{label} technical checks failed or unassessed")
        if any(
            cq["checker_execution"] not in {"passed", "not_applicable"}
            for cq in run["expected_cqs"]
        ):
            findings.append(f"{label} reviewed CQ queries did not execute successfully")
        # A skipped comparison means that the checker has no executable oracle for
        # this candidate ABox. The exact-output grades below still require both
        # reviewers to assess the manifest's natural-language expected answers.
        if any(
            cq["checker_comparison"] not in {"passed", "skipped", "not_applicable"}
            for cq in run["expected_cqs"]
        ):
            findings.append(f"{label} automatic CQ comparison failed or is unavailable")
    for role in REVIEW_ROLES:
        before, after = baseline["grades"].get(role), candidate["grades"].get(role)
        if before is None or after is None:
            findings.append(f"{role}: paired review missing")
        elif (
            not before["cq_answers_reviewed"]
            or not after["cq_answers_reviewed"]
            or not before["relevant_terms_reviewed"]
            or not after["relevant_terms_reviewed"]
        ):
            findings.append(f"{role}: reviewed expectations unassessed")
        elif GRADES[after["grade"]] > GRADES[before["grade"]]:
            findings.append(f"{role}: candidate grade is worse")
    return findings


def compare(
    manifest: dict[str, Any],
    manifest_dir: Path,
    comparison: dict[str, Any],
    comparison_dir: Path,
) -> dict[str, Any]:
    """Produce paired findings; never infer a domain grade from parser success."""
    gate = validate_manifest(manifest, manifest_dir, require_reviewed=True)
    if not gate["reviewed_ready"]:
        return {
            "ready": False,
            "errors": gate["errors"],
            "pending": gate["pending"],
            "cases": [],
        }
    if comparison.get("schema_version") != 1 or not isinstance(
        comparison.get("cases"), list
    ):
        raise ValueError("comparison needs schema_version 1 and cases array")
    pins, study_sha = _reviewed_study(comparison, gate["review_sha256"])
    held_out = {
        item["document_id"]: item
        for item in manifest["documents"]
        if item["split"] == "held_out"
    }
    supplied: dict[str, Any] = {}
    errors: list[str] = []
    for item in comparison["cases"]:
        if not isinstance(item, dict) or item.get("document_id") not in held_out:
            errors.append("comparison contains an unknown held-out document")
            continue
        key = item["document_id"]
        if key in supplied:
            errors.append(f"{key}: duplicate comparison")
        supplied[key] = item
    cases = []
    for document_id, expected in held_out.items():
        item = supplied.get(document_id, {})
        case: dict[str, Any] = {
            "document_id": document_id,
            "baseline": None,
            "candidate": None,
            "findings": [],
        }
        for variant in ("baseline", "candidate"):
            if variant not in item:
                case["findings"].append(f"{variant}: missing run")
                continue
            try:
                case[variant] = _load_run(
                    item[variant],
                    comparison_dir,
                    expected,
                    manifest["references"]["ontology"]["commit"],
                    pins[variant],
                )
            except (
                OSError,
                UnicodeError,
                ValueError,
                KeyError,
                TypeError,
                IntegrityViolation,
                InvalidRequest,
            ) as error:
                case["findings"].append(f"{variant}: invalid run ({error})")
        if case["baseline"] and case["candidate"]:
            case["findings"].extend(
                _paired_findings(case["baseline"], case["candidate"])
            )
        cases.append(case)
    return {
        "ready": not errors and all(not case["findings"] for case in cases),
        "review_sha256": gate["review_sha256"],
        "study_sha256": study_sha,
        "errors": errors,
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("comparison", type=Path)
    args = parser.parse_args(argv)
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        comparison = json.loads(args.comparison.read_text(encoding="utf-8"))
        result = compare(
            manifest, args.manifest.parent, comparison, args.comparison.parent
        )
    except (OSError, UnicodeError, ValueError, TypeError) as error:
        result = {"ready": False, "errors": [str(error)], "cases": []}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
