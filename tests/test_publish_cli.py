"""The existing local checker CLI preserves WP12 candidate and release inputs."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from datamodel_workflow.validation import run_check
from datamodel_workflow.validation.identity import digest
from datamodel_workflow.validation.local_inputs import load_validation_job
from datamodel_workflow.validation.models import ContentInput, RdfInput, ValidationInput
from tests.test_publish_atomicity import real_release_bundle

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_datamodel.py"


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
        "candidate_shape_modules": [write(item) for item in value.candidate_shape_modules],
        "cq_catalogues": {module: write(item) for module, item in value.cq_catalogues.items()},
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
    (directory / "job.json").write_text(json.dumps(job), encoding="utf-8")
    return job


def _run(directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT), str(directory / "job.json")],
                          capture_output=True, text=True, timeout=40, check=False)


def test_cli_candidate_and_final_release_match_real_checker(tmp_path: Path) -> None:
    candidate, released = real_release_bundle()
    for name, value in (("candidate", candidate.validation), ("release", released)):
        directory = tmp_path / name
        directory.mkdir()
        _job(directory, value)
        process = _run(directory)
        assert process.returncode == 0, process.stderr
        actual = json.loads(process.stdout)
        expected = run_check(value)
        assert actual["report_sha256"] == expected.report_sha256
        assert actual["catalogue"]["status"] == expected.catalogue.status == "passed"
        assert actual["shape_syntax"]["status"] == expected.shape_syntax.status == "passed"
        assert actual["blocking"] is False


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
    assert "must be relative" in escaped.stderr


def test_local_loader_separates_dependency_identity_from_file_path(tmp_path: Path) -> None:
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
    assert "must be relative" in escaped.stderr
