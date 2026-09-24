"""Load exact local checker artifacts once for checking and extraction previews."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import (
    CompetencyQuestion, ContentInput, ExpectedAnswer, RdfInput, RdfTerm,
    RegressionFixture, ValidationInput, ValidationPolicy,
)
from .identity import digest


def read_local_bytes(base: Path, name: str) -> bytes:
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(
            "RDF input path must be relative and stay within the job directory"
        )
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError("RDF input path escapes the job directory")
    return path.read_bytes()


def _rdf(base: Path, raw: dict[str, Any]) -> RdfInput:
    return RdfInput(
        path=str(raw.get("source_id", raw["path"])),
        content=read_local_bytes(base, str(raw["path"])),
        sha256=str(raw["sha256"]),
        format=raw.get("format", "turtle"),
    )


def _expected(raw: dict[str, Any] | None) -> ExpectedAnswer | None:
    if raw is None:
        return None
    rows = raw.get("rows")
    return ExpectedAnswer(
        reviewed_revision=str(raw["reviewed_revision"]),
        ask=raw.get("ask"),
        rows=tuple({key: RdfTerm(**term) for key, term in row.items()} for row in rows)
        if rows is not None
        else None,
    )


def _question(raw: dict[str, Any]) -> CompetencyQuestion:
    return CompetencyQuestion(
        cq_id=str(raw["cq_id"]),
        question=str(raw["question"]),
        origin=str(raw["origin"]),
        revision=str(raw["revision"]),
        module_id=str(raw["module_id"]),
        scope=raw["scope"],
        query=raw.get("query"),
        ordered=raw.get("ordered", False),
        expected=_expected(raw.get("expected")),
        not_applicable_reason=raw.get("not_applicable_reason"),
        applicability_review_revision=raw.get("applicability_review_revision"),
        source_commit_sha=raw.get("source_commit_sha"),
        reviewed_revision=raw.get("reviewed_revision"),
    )


def _required_expected(raw: dict[str, Any]) -> ExpectedAnswer:
    expected = _expected(raw)
    assert expected is not None
    return expected


def _candidate_hashes(base: Path, raw: object, modules: list[dict[str, Any]]) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise TypeError("candidate_source_hashes must map relative paths to SHA-256")
    hashes: dict[str, str] = {}
    local_paths = {str(item.get("source_id", item["path"])): str(item["path"])
                   for item in modules}
    for path, sha256 in raw.items():
        if not isinstance(path, str) or not isinstance(sha256, str):
            raise TypeError("candidate source path and SHA-256 must be strings")
        content = read_local_bytes(base, local_paths.get(path, path))
        if digest(content) != sha256:
            raise ValueError(f"SHA-256 mismatch for candidate source: {path}")
        hashes[path] = sha256
    return hashes


def load_validation_job(path: Path) -> ValidationInput:
    """Read job-relative bytes; this establishes integrity, not release authority."""
    job = json.loads(path.read_text(encoding="utf-8"))
    base = path.resolve().parent
    return validation_from_job(job, base)


def validation_from_job(job: dict[str, Any], base: Path) -> ValidationInput:
    """Resolve an embedded contract using the same bounded local-path rules."""
    return ValidationInput(
        closure_sha256=job["closure_sha256"],
        modules=tuple(_rdf(base, item) for item in job["modules"]),
        abox=_rdf(base, job["abox"]),
        shapes=_rdf(base, job["shapes"]) if job.get("shapes") else None,
        cqs=tuple(_question(item) for item in job.get("cqs", [])),
        policy=ValidationPolicy(**job.get("policy", {})),
        owned_terms=tuple(job.get("owned_terms", [])),
        unconstrained_terms=job.get("unconstrained_terms", {}),
        manifest_json=read_local_bytes(base, job["manifest_path"])
        if job.get("manifest_path")
        else None,
        shapes_origin=job.get("shapes_origin"),
        shapes_review_revision=job.get("shapes_review_revision"),
        accepted_examples=tuple(
            RegressionFixture(
                fixture_id=item["fixture_id"],
                abox=_rdf(base, item["abox"]),
                reviewed_revision=item["reviewed_revision"],
                expected_by_cq={
                    key: _required_expected(expected)
                    for key, expected in item.get("expected_by_cq", {}).items()
                    if expected is not None
                },
            )
            for item in job.get("accepted_examples", [])
        ),
        cq_catalogues={
            module_id: ContentInput(
                path=item["path"],
                content=read_local_bytes(base, item["path"]),
                sha256=item["sha256"],
            )
            for module_id, item in job.get("cq_catalogues", {}).items()
        },
        candidate_tree_sha256=job.get("candidate_tree_sha256"),
        candidate_owned_paths=tuple(job.get("candidate_owned_paths", [])),
        candidate_source_hashes=_candidate_hashes(
            base, job.get("candidate_source_hashes", {}), job["modules"]),
        candidate_shape_modules=tuple(
            _rdf(base, item) for item in job.get("candidate_shape_modules", [])
        ),
    )
