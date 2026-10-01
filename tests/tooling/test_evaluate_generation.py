"""Synthetic exported runs exercise pairing, not historical quality."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_evidence

from copy import deepcopy

import json
from pathlib import Path
from typing import Any

import pytest
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter

from scripts import evaluate_generation as evaluation
from scripts import evaluation_baseline as baseline
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import (
    ModellingInput,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import encode_modelling_result
from datamodel_workflow.generation.prompts import PromptSource, bundled_modelling_prompt
from tests.support.modelling import (
    SOURCE as FIXTURE_SOURCE,
    model_response,
    modelling_inputs,
    plan_response,
    source_document,
)

SOURCE = PromptSource.model_validate(FIXTURE_SOURCE.model_dump(mode="json"))


def _manifest(tmp_path: Path) -> dict[str, Any]:
    documents = []
    for name, text, split, mode in (
        ("dev", "Synthetic development text", "development", "batch_extraction"),
        ("s1", "Alice petitioned.", "held_out", "expert_modelling"),
    ):
        path = tmp_path / f"{name}.txt"
        path.write_text(text, encoding="utf-8")
        document = baseline.candidate_document(
            path,
            tmp_path,
            document_id=name,
            revision="v1",
            origin="synthetic test",
            split=split,
            user_story=mode,
        )
        document["intent"] = (
            "Model petitioners in both documents."
            if name == "s1"
            else "Synthetic petition intent"
        )
        if name == "s1":
            document["segments"][0]["segment_id"] = "all"
        document["expected_relevant_terms"] = []
        document["expected_cqs"] = [
            {
                "cq_id": "known",
                "scope": "document",
                "outcome": "answer",
                "expected_answer": "true",
            }
        ]
        documents.append(document)
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "status": "reviewed",
        "proposed_split": {"development": 1, "held_out": 1},
        "grading_rubric": "Synthetic test-only grading rubric.",
        "references": {
            "ontology": {
                "repository": "HisQu/test",
                "commit": "a" * 40,
                "paths": ["own.ttl"],
            },
            "prompt_set": {
                "repository": SOURCE.repository,
                "commit": SOURCE.commit_sha,
                "paths": [SOURCE.path],
            },
            "cq_catalogue": {
                "repository": "HisQu/test",
                "commit": "a" * 40,
                "paths": ["own-cqs.json"],
            },
        },
        "documents": documents,
    }
    manifest["approvals"] = [
        {
            "role": role,
            "name": "Synthetic reviewer",
            "date": "2026-09-25",
            "review_sha256": baseline.review_fingerprint(manifest),
        }
        for role in baseline.REVIEW_ROLES
    ]
    assert baseline.validate_manifest(manifest, tmp_path, require_reviewed=True)[
        "reviewed_ready"
    ]
    return manifest


@pytest.mark.asyncio
async def test_compares_exact_pinned_run_and_explicit_review(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    manifest = _manifest(tmp_path)
    inputs = modelling_inputs(
        evidence=modelling_evidence(
            sources=(source_document("s1", "Alice petitioned."),)
        )
    )
    prepared = prepare_modelling(
        ModellingInput.model_validate_json(inputs.model_dump_json()),
        prompt_yaml=bundled_modelling_prompt(),
        source=SOURCE,
    )
    adapter = MockAdapter(
        [
            CompletionResponse(
                message=Message(role="assistant", content=plan_response())
            ),
            CompletionResponse(
                message=Message(role="assistant", content=model_response())
            ),
        ]
    )
    output = encode_modelling_result(
        prepared,
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(adapter)),
            bounded_executor=run_bounded,
        ),
    )
    assert output.status == "proposed" and output.report.valid
    model = next(
        stage
        for stage in output.stages
        if stage.stage_id == output.selected_model_stage_id
    )
    assert model.candidate is not None and model.candidate.contract_report is not None
    checker_hash = model.candidate.contract_report.report_sha256
    prepared_path, output_path = tmp_path / "prepared.json", tmp_path / "output.json"
    prepared_path.write_text(prepared.model_dump_json(), encoding="utf-8")
    output_path.write_text(output.model_dump_json(), encoding="utf-8")
    candidate_prepared = prepare_modelling(
        inputs,
        prompt_yaml=bundled_modelling_prompt(),
        source=PromptSource(
            repository=SOURCE.repository,
            commit_sha="b" * 40,
            path=SOURCE.path,
            scope="default",
        ),
    )
    candidate_prepared_path = tmp_path / "candidate-prepared.json"
    candidate_prepared_path.write_text(
        candidate_prepared.model_dump_json(), encoding="utf-8"
    )
    output_hash = baseline.digest(output_path.read_bytes())
    grades = {
        role: {
            "name": "Synthetic reviewer",
            "grade": "minor_edits",
            "output_sha256": output_hash,
            "cq_answers_reviewed": True,
            "relevant_terms_reviewed": True,
        }
        for role in baseline.REVIEW_ROLES
    }
    run = {"prepared": prepared_path.name, "output": output_path.name, "grades": grades}
    candidate_run = {**run, "prepared": candidate_prepared_path.name}
    study: dict[str, Any] = {
        "manifest_review_sha256": baseline.review_fingerprint(manifest),
        "prompt_pins": {
            "baseline": {
                "repository": SOURCE.repository,
                "commit": SOURCE.commit_sha,
                "path": SOURCE.path,
                "sha256": prepared.prompt_sha256,
            },
            "candidate": {
                "repository": SOURCE.repository,
                "commit": "b" * 40,
                "path": SOURCE.path,
                "sha256": prepared.prompt_sha256,
            },
        },
    }
    study["approvals"] = [
        {
            "role": role,
            "name": "Synthetic reviewer",
            "date": "2026-09-25",
            "review_sha256": baseline.review_fingerprint(study),
        }
        for role in baseline.REVIEW_ROLES
    ]
    comparison = {
        "schema_version": 1,
        "cases": [
            {
                "document_id": "s1",
                "baseline": run,
                "candidate": candidate_run,
            }
        ],
        "study": study,
    }
    manifest_path, comparison_path = (
        tmp_path / "manifest.json",
        tmp_path / "comparison.json",
    )
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    comparison_path.write_text(json.dumps(comparison), encoding="utf-8")
    result = evaluation.compare(manifest, tmp_path, comparison, tmp_path)
    assert result["cases"][0]["baseline"]["checker_report_sha256"] == checker_hash
    assert result["cases"][0]["candidate"]["checker_report_sha256"] == checker_hash
    observed_cq = result["cases"][0]["candidate"]["expected_cqs"][0]
    assert observed_cq["checker_execution"] == "passed"
    assert (
        observed_cq["checker_comparison"] == "skipped"
    )  # No oracle for this new ABox.
    assert observed_cq["observed_ask"] is True
    assert result["ready"] is True, result
    assert result["cases"][0]["candidate"]["prompt_source"]["commit_sha"] == "b" * 40

    # A recorded attempt remains comparable even if today's authoring parser changes.
    from datamodel_workflow.generation import pipelines

    with monkeypatch.context() as changed_parser:

        def unsupported_recipe(_yaml):
            raise ValueError("current authoring format changed")

        changed_parser.setattr(pipelines, "parse_prompt_set", unsupported_recipe)
        assert evaluation.compare(manifest, tmp_path, comparison, tmp_path) == result

    # Borrowed source facts, a broken graph hash and absent execution facts cannot
    # be presented as a reviewed run under otherwise correct study pins.
    for altered in (
        candidate_prepared.model_copy(
            update={
                "resolved_workflow": prepared.resolved_workflow,
                "resolved_workflow_sha256": prepared.resolved_workflow_sha256,
            }
        ),
        candidate_prepared.model_copy(update={"resolved_workflow_sha256": "0" * 64}),
        candidate_prepared.model_copy(
            update={
                "resolved_workflow": None,
                "resolved_workflow_sha256": None,
            }
        ),
    ):
        candidate_prepared_path.write_text(altered.model_dump_json(), encoding="utf-8")
        rejected = evaluation.compare(manifest, tmp_path, comparison, tmp_path)
        assert rejected["ready"] is False
        assert rejected["cases"][0]["candidate"] is None
        assert rejected["cases"][0]["baseline"] == result["cases"][0]["baseline"]
        assert rejected["cases"][0]["findings"]
        assert evaluation.main([str(manifest_path), str(comparison_path)]) == 1
        assert json.loads(capsys.readouterr().out) == rejected
    candidate_prepared_path.write_text(
        candidate_prepared.model_dump_json(), encoding="utf-8"
    )
    assert evaluation.compare(manifest, tmp_path, comparison, tmp_path) == result

    comparison["cases"][0]["candidate"] = {**candidate_run, "grades": {}}
    missing_review = evaluation.compare(manifest, tmp_path, comparison, tmp_path)
    assert missing_review["ready"] is False
    assert missing_review["cases"][0]["candidate"]["grades"] == {}

    unreviewed_grades = {role: dict(grade) for role, grade in grades.items()}
    unreviewed_grades[baseline.REVIEW_ROLES[0]]["cq_answers_reviewed"] = False
    comparison["cases"][0]["candidate"] = {**candidate_run, "grades": unreviewed_grades}
    unreviewed = evaluation.compare(manifest, tmp_path, comparison, tmp_path)
    assert unreviewed["ready"] is False
    assert (
        unreviewed["cases"][0]["candidate"]["grades"][baseline.REVIEW_ROLES[0]][
            "cq_answers_reviewed"
        ]
        is False
    )

    for check, status in (
        ("execution", "failed"),
        ("execution", "skipped"),
        ("comparison", "failed"),
        ("comparison", "unavailable"),
    ):
        failed_output = output.model_dump(mode="json")
        model_stage = next(
            stage
            for stage in failed_output["stages"]
            if stage["stage_id"] == output.selected_model_stage_id
        )
        model_stage["candidate"]["contract_report"]["cqs"][0][check]["status"] = status
        failed_path = tmp_path / f"{status}-{check}-output.json"
        failed_path.write_text(json.dumps(failed_output), encoding="utf-8")
        failed_grades = {
            role: {**grade, "output_sha256": baseline.digest(failed_path.read_bytes())}
            for role, grade in grades.items()
        }
        comparison["cases"][0]["candidate"] = {
            "prepared": candidate_prepared_path.name,
            "output": failed_path.name,
            "grades": failed_grades,
        }
        failed_check = evaluation.compare(manifest, tmp_path, comparison, tmp_path)
        assert failed_check["ready"] is False
        assert (
            failed_check["cases"][0]["candidate"]["expected_cqs"][0][f"checker_{check}"]
            == status
        )

    failed_path = tmp_path / "failed-output.json"
    failed_path.write_text(
        output.model_copy(update={"status": "needs_review"}).model_dump_json(),
        encoding="utf-8",
    )
    failed_hash = baseline.digest(failed_path.read_bytes())
    failed_grades = {
        role: {**grade, "output_sha256": failed_hash} for role, grade in grades.items()
    }
    comparison["cases"][0]["candidate"] = {
        "prepared": candidate_prepared_path.name,
        "output": failed_path.name,
        "grades": failed_grades,
    }
    failed = evaluation.compare(manifest, tmp_path, comparison, tmp_path)
    assert failed["ready"] is False
    assert failed["cases"][0]["candidate"]["status"] == "needs_review"
    assert failed["cases"][0]["candidate"]["technical_valid"] is False

    comparison["cases"][0]["candidate"] = candidate_run
    study["prompt_pins"]["candidate"]["commit"] = "c" * 40
    input_before_rejection = manifest
    before = deepcopy((input_before_rejection, comparison))
    with pytest.raises(ValueError):
        evaluation.compare(input_before_rejection, tmp_path, comparison, tmp_path)
    assert (input_before_rejection, comparison) == before
    study["prompt_pins"]["candidate"]["commit"] = "b" * 40
    manifest["documents"][1]["source"]["revision"] = "v2"
    stale = evaluation.compare(manifest, tmp_path, comparison, tmp_path)
    assert stale["ready"] is False
    assert stale["errors"]  # Changing a reviewed fixture invalidates approval.


def test_committed_empty_scaffold_cannot_report_quality(tmp_path: Path) -> None:
    path = Path(__file__).parents[1] / "fixtures" / "evaluation" / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    result = evaluation.compare(
        manifest, path.parent, {"schema_version": 1, "cases": []}, tmp_path
    )
    assert result["ready"] is False
    assert result["pending"]
