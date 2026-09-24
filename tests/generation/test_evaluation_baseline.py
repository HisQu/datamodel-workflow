"""Synthetic temporary texts test the validator, never the domain gold standard."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from scripts import evaluation_baseline as baseline

MANIFEST = Path(__file__).parent.parent / "fixtures" / "evaluation" / "manifest.json"


def _candidate(
    tmp_path: Path, text: str = "TEST ONLY: A\r\nB \u00e4\U0001f4dc"
) -> dict[str, Any]:
    source = tmp_path / "source.txt"
    source.write_bytes(text.encode("utf-8"))
    return baseline.candidate_document(
        source,
        tmp_path,
        document_id="test-only-1",
        revision="test-revision",
        origin="synthetic unit test, not corpus material",
        split="development",
        user_story="expert_modelling",
    )


def _manifest(tmp_path: Path) -> dict[str, Any]:
    manifest: dict[str, Any] = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["documents"] = [_candidate(tmp_path)]
    return manifest


def _approve(manifest: dict[str, Any]) -> None:
    # These fictional records exercise bookkeeping; they are not domain approvals.
    manifest["approvals"] = [
        {
            "role": role,
            "name": f"Test-only {role}",
            "date": "2026-09-22",
            "review_sha256": baseline.review_fingerprint(manifest),
        }
        for role in ("johannes", "historian")
    ]


def _ready_manifest(tmp_path: Path) -> dict[str, Any]:
    manifest = _manifest(tmp_path)
    second = tmp_path / "second.txt"
    second.write_text("TEST ONLY: distinct second text", encoding="utf-8")
    manifest["documents"].append(
        baseline.candidate_document(
            second,
            tmp_path,
            document_id="test-only-2",
            revision="test-revision",
            origin="synthetic unit test",
            split="held_out",
            user_story="batch_extraction",
        )
    )
    manifest["proposed_split"] = {"development": 1, "held_out": 1}
    manifest["grading_rubric"] = (
        "Synthetic test rubric only; no domain criteria approved."
    )
    manifest["references"] = {
        name: {
            "repository": "test-only/repo",
            "commit": "1" * 40,
            "paths": ["test-only.txt"],
        }
        for name in baseline.REFERENCES
    }
    for document in manifest["documents"]:
        document["intent"] = "Synthetic validator test"
        document["expected_relevant_terms"] = []
        document["expected_cqs"] = [
            {
                "cq_id": "test-cq",
                "scope": "test-only",
                "outcome": "answer",
                "expected_answer": "Synthetic expected answer",
            }
        ]
    manifest["status"] = "reviewed"
    _approve(manifest)
    return manifest


def test_committed_scaffold_is_valid_but_cannot_pass_reviewed_gate() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    result = baseline.validate_manifest(manifest, MANIFEST.parent)
    assert result["valid"] is True
    assert result["reviewed_ready"] is False
    assert manifest["documents"] == []
    assert manifest["grading_rubric"] is None
    assert manifest["proposed_split"] == {"development": 10, "held_out": 10}
    assert any("immutable reference" in message for message in result["pending"])
    assert (
        baseline.validate_manifest(manifest, MANIFEST.parent, require_reviewed=True)[
            "valid"
        ]
        is False
    )


def test_one_person_can_review_both_perspectives(tmp_path: Path) -> None:
    manifest = _ready_manifest(tmp_path)
    for approval in manifest["approvals"]:
        approval["name"] = "Test-only dual-role reviewer"
    result = baseline.validate_manifest(manifest, tmp_path, require_reviewed=True)
    assert result["reviewed_ready"] is True


def test_candidate_preserves_utf8_bytes_newlines_and_unicode_offsets(
    tmp_path: Path,
) -> None:
    manifest = _manifest(tmp_path)
    document = manifest["documents"][0]
    raw = (tmp_path / "source.txt").read_bytes()
    assert document["source"]["sha256"] == baseline.digest(raw)
    assert document["segments"][0]["end"] == len(raw.decode("utf-8"))
    assert document["segments"][0]["end"] < len(raw)
    result = baseline.validate_manifest(manifest, tmp_path)
    assert result["valid"] is True
    assert result["pending"]
    (tmp_path / "source.txt").write_bytes(raw.replace(b"\r\n", b"\n"))
    result = baseline.validate_manifest(manifest, tmp_path)
    assert any("source SHA-256 mismatch" in error for error in result["errors"])


@pytest.mark.parametrize("path", ["../outside.txt", "/absolute.txt", "missing.txt"])
def test_missing_or_escaping_source_paths_fail(tmp_path: Path, path: str) -> None:
    manifest = _manifest(tmp_path)
    manifest["documents"][0]["source"]["path"] = path
    assert baseline.validate_manifest(manifest, tmp_path)["valid"] is False


@pytest.mark.parametrize(
    "change",
    [
        {"start": -1},
        {"end": 1000},
        {"start": True},
        {"sha256": "0" * 64},
    ],
)
def test_segment_corruption_fails(tmp_path: Path, change: dict[str, Any]) -> None:
    manifest = _manifest(tmp_path)
    manifest["documents"][0]["segments"][0].update(change)
    assert baseline.validate_manifest(manifest, tmp_path)["valid"] is False


def test_duplicate_identity_or_text_cannot_leak_into_held_out(tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    duplicate = deepcopy(manifest["documents"][0])
    duplicate["split"] = "held_out"
    manifest["documents"].append(duplicate)
    result = baseline.validate_manifest(manifest, tmp_path)
    assert any("document_id" in error for error in result["errors"])
    assert any("duplicate source" in error for error in result["errors"])
    duplicate["document_id"] = "different-id"
    other = tmp_path / "same-normalized.txt"
    other.write_text("TEST ONLY: A B \u00e4\U0001f4dc", encoding="utf-8")
    duplicate["source"].update(
        path=other.name, sha256=baseline.digest(other.read_bytes())
    )
    result = baseline.validate_manifest(manifest, tmp_path)
    assert any("duplicate source" in error for error in result["errors"])


def test_reviewed_gate_requires_complete_expectations_and_both_approvals(
    tmp_path: Path,
) -> None:
    manifest = _ready_manifest(tmp_path)
    assert (
        baseline.validate_manifest(manifest, tmp_path, require_reviewed=True)[
            "reviewed_ready"
        ]
        is True
    )
    manifest["approvals"].pop()
    result = baseline.validate_manifest(manifest, tmp_path, require_reviewed=True)
    assert result["valid"] is False
    assert any("historian approval" in message for message in result["pending"])


@pytest.mark.parametrize(
    "change", ["intent", "reference", "split", "source_revision", "rubric"]
)
def test_approvals_are_invalidated_by_material_changes(
    tmp_path: Path, change: str
) -> None:
    manifest = _ready_manifest(tmp_path)
    if change == "intent":
        manifest["documents"][0]["intent"] = "Changed user intent"
    elif change == "reference":
        manifest["references"]["ontology"]["commit"] = "2" * 40
    elif change == "split":
        manifest["documents"][0]["split"] = "held_out"
    elif change == "rubric":
        manifest["grading_rubric"] = "Changed grading criteria"
    else:
        manifest["documents"][0]["source"]["revision"] = "changed"
    result = baseline.validate_manifest(manifest, tmp_path)
    assert result["valid"] is False
    assert any("stale" in message for message in result["pending"])


@pytest.mark.parametrize("rubric", [None, "", "  ", {}, []])
def test_reviewed_gate_requires_nonempty_grading_rubric(
    tmp_path: Path, rubric: object
) -> None:
    manifest = _ready_manifest(tmp_path)
    manifest["grading_rubric"] = rubric
    _approve(manifest)
    result = baseline.validate_manifest(manifest, tmp_path, require_reviewed=True)
    assert result["valid"] is False
    assert any(
        "grading_rubric" in message for message in result["errors"] + result["pending"]
    )


def test_omitted_grading_rubric_stays_pending_until_supplied(tmp_path: Path) -> None:
    manifest = _ready_manifest(tmp_path)
    del manifest["grading_rubric"]
    _approve(manifest)
    assert baseline.validate_manifest(manifest, tmp_path)["valid"] is False
    manifest["status"] = "candidate"
    result = baseline.validate_manifest(manifest, tmp_path)
    assert result["valid"] is True
    assert any("grading_rubric" in message for message in result["pending"])


def test_unknown_terms_are_distinct_from_reviewed_empty_set(tmp_path: Path) -> None:
    manifest = _ready_manifest(tmp_path)
    manifest["documents"][0]["expected_relevant_terms"] = None
    _approve(manifest)
    result = baseline.validate_manifest(manifest, tmp_path)
    assert result["valid"] is False
    assert any("null is not an empty set" in message for message in result["pending"])


@pytest.mark.parametrize("outcome", ["answer", "no_answer", "out_of_scope"])
def test_cq_outcomes_need_explicit_evidence(tmp_path: Path, outcome: str) -> None:
    manifest = _ready_manifest(tmp_path)
    cq = manifest["documents"][0]["expected_cqs"][0]
    cq.update(outcome=outcome, expected_answer=None)
    _approve(manifest)
    assert baseline.validate_manifest(manifest, tmp_path)["valid"] is False
    cq["expected_answer" if outcome == "answer" else "reason"] = "Test-only evidence"
    _approve(manifest)
    assert baseline.validate_manifest(manifest, tmp_path)["valid"] is True


@pytest.mark.parametrize("reference", ["main", "v1.2.3", "123abcd"])
def test_mutable_or_short_reference_is_rejected(tmp_path: Path, reference: str) -> None:
    manifest = _ready_manifest(tmp_path)
    manifest["references"]["ontology"]["commit"] = reference
    _approve(manifest)
    assert baseline.validate_manifest(manifest, tmp_path)["valid"] is False


@pytest.mark.parametrize(
    "bad", [None, [], 1, {"schema_version": True}, {"documents": [None]}]
)
def test_malformed_manifest_returns_findings(bad: object, tmp_path: Path) -> None:
    assert baseline.validate_manifest(bad, tmp_path)["valid"] is False


def test_cli_exit_codes_separate_scaffold_and_reviewed_gates(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert baseline.main(["validate", str(MANIFEST)]) == 0
    assert json.loads(capsys.readouterr().out)["reviewed_ready"] is False
    assert baseline.main(["validate", str(MANIFEST), "--require-reviewed"]) == 1
    assert json.loads(capsys.readouterr().out)["valid"] is False


def test_candidate_cli_emits_metadata_and_pending_labels_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _candidate(tmp_path)
    assert (
        baseline.main(
            [
                "candidate",
                str(tmp_path / "source.txt"),
                "--root",
                str(tmp_path),
                "--document-id",
                "test-only-1",
                "--revision",
                "revision-1",
                "--origin",
                "test-only",
                "--split",
                "held_out",
                "--user-story",
                "batch_extraction",
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    candidate = json.loads(output)
    assert candidate["intent"] is None
    assert candidate["expected_cqs"] == []
    assert candidate["split"] == "held_out"
    assert "TEST ONLY: A" not in output


def test_cli_invalid_json_returns_json_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "invalid.json"
    path.write_text("not json", encoding="utf-8")
    assert baseline.main(["validate", str(path)]) == 1
    assert json.loads(capsys.readouterr().out)["valid"] is False
