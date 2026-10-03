"""The existing local checker CLI preserves WP12 candidate and release inputs."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import json
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.runtime.validation_inputs import load_validation_job
from datamodel_workflow.datamodel.validation.models import (
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    RdfTerm,
    ValidationInput,
    ValidationPolicy,
)
from tests.support.publication import real_release_bundle

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_datamodel.py"


def _job(directory: Path, value: ValidationInput) -> dict:
    def write(item: RdfInput | ContentInput) -> dict[str, str]:
        path = directory / item.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(item.content)
        entry = {"path": item.path, "sha256": item.sha256}
        if isinstance(item, RdfInput):
            entry["format"] = item.format
        return entry

    job = {
        "closure_sha256": value.closure_sha256,
        "modules": [write(item) for item in value.modules],
        "abox": write(value.abox),
        "shapes": write(value.shapes) if value.shapes else None,
        "candidate_shape_modules": [
            write(item) for item in value.candidate_shape_modules
        ],
        "cq_catalogues": {
            module: write(item) for module, item in value.cq_catalogues.items()
        },
        "cqs": [asdict(item) for item in value.cqs],
        "policy": asdict(value.policy),
        "owned_terms": list(value.owned_terms),
        "unconstrained_terms": dict(value.unconstrained_terms),
        "shapes_origin": value.shapes_origin,
        "shapes_review_revision": value.shapes_review_revision,
        "candidate_tree_sha256": value.candidate_tree_sha256,
        "candidate_owned_paths": list(value.candidate_owned_paths),
        "candidate_source_hashes": dict(value.candidate_source_hashes),
    }
    if value.manifest_json is not None:
        (directory / "manifest.json").write_bytes(value.manifest_json)
        job["manifest_path"] = "manifest.json"
    if value.current_sample_expectations is not None:
        job["current_sample_expectations"] = {
            key: asdict(answer)
            for key, answer in value.current_sample_expectations.items()
        }
    (directory / "job.json").write_text(json.dumps(job), encoding="utf-8")
    return job


def _run(directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(directory / "job.json")],
        capture_output=True,
        text=True,
        timeout=40,
        check=False,
    )


def test_cli_candidate_and_final_release_match_real_checker(tmp_path: Path) -> None:
    candidate, released = real_release_bundle()
    for name, value in (("candidate", candidate.validation), ("release", released)):
        directory = tmp_path / name
        directory.mkdir()
        _job(directory, value)
        assert "current_sample_expectations" not in json.loads(
            (directory / "job.json").read_text()
        )
        process = _run(directory)
        assert process.returncode == 0, process.stderr
        actual = json.loads(process.stdout)
        expected = run_check(value, bounded_executor=run_bounded)
        assert actual["report_sha256"] == expected.report_sha256
        assert actual["catalogue"]["status"] == expected.catalogue.status == "passed"
        assert (
            actual["shape_syntax"]["status"] == expected.shape_syntax.status == "passed"
        )
        assert actual["blocking"] is False


def test_cli_uses_reviewed_current_sample_instead_of_catalogue_answer(
    tmp_path: Path,
) -> None:
    candidate, _ = real_release_bundle()
    value = replace(
        candidate.validation,
        policy=replace(
            candidate.validation.policy,
            max_seconds=20,
        ),
    )
    empty = b""
    reviews = {cq.cq_id: ExpectedAnswer("current:1", ask=False) for cq in value.cqs}
    current = replace(
        value,
        abox=RdfInput("abox.ttl", empty, digest(empty)),
        current_sample_expectations=reviews,
    )
    job = _job(tmp_path, current)
    loaded = load_validation_job(tmp_path / "job.json")
    assert loaded.current_sample_expectations == reviews
    checked = _run(tmp_path)
    assert checked.returncode == 0, (checked.stdout, checked.stderr)
    assert (
        json.loads(checked.stdout)["report_sha256"]
        == run_check(current, bounded_executor=run_bounded).report_sha256
    )
    assert job["current_sample_expectations"]["known"]["ask"] is False

    job["current_sample_expectations"]["known"]["reviewed_revision"] = "current:2"
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    revised_review = _run(tmp_path)
    assert revised_review.returncode == 0, (
        revised_review.stdout,
        revised_review.stderr,
    )
    assert (
        json.loads(revised_review.stdout)["report_sha256"]
        != json.loads(checked.stdout)["report_sha256"]
    )
    job["current_sample_expectations"]["known"]["reviewed_revision"] = "current:1"
    job["current_sample_expectations"]["known"]["ask"] = True
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    wrong = _run(tmp_path)
    assert wrong.returncode == 1, wrong.stderr
    assert json.loads(wrong.stdout)["cqs"][0]["comparison"]["status"] == "failed"

    del job["current_sample_expectations"]["new"]
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    missing = _run(tmp_path)
    assert missing.returncode == 1, missing.stderr
    assert "missing reviewed current-sample outcome" in missing.stdout

    job["current_sample_expectations"]["known"]["ask"] = False
    job["current_sample_expectations"]["new"] = asdict(reviews["new"])
    job["current_sample_expectations"]["unknown"] = asdict(reviews["new"])
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    unknown = _run(tmp_path)
    assert unknown.returncode == 1, unknown.stderr
    assert "unknown: current-sample outcome is not applicable" in unknown.stdout


def test_cli_distinguishes_empty_select_review_from_missing_answer(
    tmp_path: Path,
) -> None:
    candidate, _ = real_release_bundle()
    base = candidate.validation
    select = replace(
        base.cqs[0],
        cq_id="selected",
        query="SELECT ?s WHERE { ?s a <https://example.test/Person> }",
        expected=ExpectedAnswer(
            "base:1",
            rows=(
                {
                    "s": RdfTerm("uri", "https://example.test/alice"),
                },
            ),
        ),
    )
    empty = b""
    value = replace(
        base,
        abox=RdfInput("abox.ttl", empty, digest(empty)),
        cqs=(select,),
        policy=ValidationPolicy(),
        manifest_json=None,
        cq_catalogues={},
        candidate_tree_sha256=None,
        candidate_source_hashes={},
        candidate_owned_paths=(),
        current_sample_expectations={
            "selected": ExpectedAnswer(
                "current:1",
                rows=(),
            )
        },
    )
    job = _job(tmp_path, value)
    checked = _run(tmp_path)
    assert checked.returncode == 0, checked.stderr
    assert json.loads(checked.stdout)["cqs"][0]["comparison"]["status"] == "passed"
    assert load_validation_job(tmp_path / "job.json").current_sample_expectations == (
        value.current_sample_expectations
    )

    job["current_sample_expectations"] = {}
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    exploratory = _run(tmp_path)
    assert exploratory.returncode == 0, exploratory.stderr
    observed = json.loads(exploratory.stdout)["cqs"][0]
    assert observed["execution"]["status"] == "passed"
    assert observed["comparison"]["status"] == "skipped"
    assert observed["observed_rows"] == []

    job["policy"]["require_reviewed"] = True
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    missing = _run(tmp_path)
    assert missing.returncode == 1, missing.stderr
    assert "selected: missing reviewed current-sample outcome" in missing.stdout


@pytest.mark.parametrize(
    "raw",
    [
        None,
        [],
        {"known": None},
        {"known": {"ask": False}},
        {"known": {"reviewed_revision": "current:1", "ask": "false"}},
        {"known": {"reviewed_revision": "current:1", "ask": False, "rows": []}},
        {"known": {"reviewed_revision": "current:1", "ask": False, "extra": 1}},
    ],
)
def test_cli_rejects_malformed_current_sample_map(tmp_path: Path, raw: object) -> None:
    candidate, _ = real_release_bundle()
    job = _job(tmp_path, candidate.validation)
    job["current_sample_expectations"] = raw
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    result = _run(tmp_path)
    assert result.returncode == 2
    assert (
        "current-sample" in result.stderr
        or "current_sample_expectations" in result.stderr
    )


@pytest.mark.parametrize("location", ["catalogue", "fixture"])
@pytest.mark.parametrize(
    "answer",
    [
        {"reviewed_revision": "review:1", "ask": "false"},
        {"reviewed_revision": "review:1", "ask": False, "extra": 1},
        {"reviewed_revision": "review:1", "ask": False, "rows": []},
        {
            "reviewed_revision": "review:1",
            "rows": [
                {
                    "s": {
                        "kind": "uri",
                        "value": "https://example.test/a",
                        "extra": 1,
                    }
                }
            ],
        },
    ],
)
def test_cli_rejects_malformed_legacy_answers(
    tmp_path: Path,
    location: str,
    answer: dict,
) -> None:
    candidate, _ = real_release_bundle()
    job = _job(tmp_path, candidate.validation)
    if location == "catalogue":
        job["cqs"][0]["expected"] = answer
    else:
        job["accepted_examples"] = [
            {
                "fixture_id": "fixture",
                "abox": job["abox"],
                "reviewed_revision": "fixture:1",
                "expected_by_cq": {"known": answer},
            }
        ]
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    result = _run(tmp_path)
    assert result.returncode == 2, result.stderr
    assert "reviewed" in result.stderr


@pytest.mark.parametrize(
    ("location", "field", "value"),
    [
        ("cq", "ordered", "false"),
        ("cq", "scope", "unsupported"),
        ("cq", "cq_id", 17),
        ("cq", "unknown", True),
        ("policy", "scope", "unsupported"),
        ("policy", "require_reviewed", "false"),
        ("policy", "unknown", True),
    ],
)
def test_cli_rejects_malformed_question_and_policy_before_check(
    tmp_path: Path,
    location: str,
    field: str,
    value: object,
) -> None:
    candidate, _ = real_release_bundle()
    job = _job(tmp_path, candidate.validation)
    target = job["cqs"][0] if location == "cq" else job["policy"]
    target[field] = value
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    result = _run(tmp_path)
    assert result.returncode == 2, (result.stdout, result.stderr)
    assert (
        f"invalid {'CQ record' if location == 'cq' else 'validation policy'}"
        in result.stderr
    )
    assert not result.stdout


def test_cli_rejects_tampered_combined_shape_and_escape_path(tmp_path: Path) -> None:
    candidate, _ = real_release_bundle()
    job = _job(tmp_path, candidate.validation)
    shape_path = tmp_path / job["shapes"]["path"]
    shape_path.write_bytes(b"")
    job["shapes"]["sha256"] = digest(b"")
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    tampered = _run(tmp_path)
    assert tampered.returncode == 1, tampered.stderr
    assert json.loads(tampered.stdout)["shape_syntax"]["status"] == "failed"

    job["candidate_source_hashes"]["../outside.ttl"] = "a" * 64
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    escaped = _run(tmp_path)
    assert escaped.returncode == 2
    assert json.loads(escaped.stderr)["code"] == "validation.local.path_invalid"


def test_local_loader_separates_dependency_identity_from_file_path(
    tmp_path: Path,
) -> None:
    _, released = real_release_bundle()
    job = _job(tmp_path, released)
    entry = job["modules"][0]
    original = entry["path"]
    entry["source_id"] = "https://example.test/read-only-ontology"
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    loaded = load_validation_job(tmp_path / "job.json")
    assert loaded.modules[0].path == entry["source_id"]
    assert loaded.modules[0].content == (tmp_path / original).read_bytes()

    # The alias grants no path escape or hash override.
    entry["path"] = "../outside.ttl"
    (tmp_path / "job.json").write_text(json.dumps(job), encoding="utf-8")
    escaped = _run(tmp_path)
    assert escaped.returncode == 2
    assert json.loads(escaped.stderr)["code"] == "validation.local.path_invalid"
