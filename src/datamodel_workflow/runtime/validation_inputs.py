"""Load exact local checker artifacts once for checking and extraction previews."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.datamodel.validation.catalogue import decode_cq_rows
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    RegressionFixture,
    ValidationInput,
    validated_policy,
)
from datamodel_workflow.datamodel.validation.identity import digest

_EXPECTED_ANSWER = TypeAdapter(ExpectedAnswer)


def read_local_bytes(base: Path, name: str) -> bytes:
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise InvalidRequest(
            "RDF input path must be relative and stay within the job directory",
            code="validation.local.path_invalid",
        )
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()):
        raise InvalidRequest(
            "RDF input path escapes the job directory",
            code="validation.local.path_escape",
        )
    return path.read_bytes()


def _rdf(base: Path, raw: dict[str, Any]) -> RdfInput:
    return RdfInput(
        path=str(raw.get("source_id", raw["path"])),
        content=read_local_bytes(base, str(raw["path"])),
        sha256=str(raw["sha256"]),
        format=raw.get("format", "turtle"),
    )


def _expected(raw: object) -> ExpectedAnswer | None:
    """Decode every reviewed answer with the same strict JSON contract."""
    if raw is None:
        return None
    try:
        expected = _EXPECTED_ANSWER.validate_json(
            json.dumps(raw),
            strict=True,
            extra="forbid",
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid reviewed answer: {exc}") from exc
    _validate_expected(expected)
    return expected


def _validate_expected(expected: ExpectedAnswer) -> None:
    if not expected.reviewed_revision.strip():
        raise ValueError("reviewed answer needs a nonempty text revision")
    if (expected.ask is None) == (expected.rows is None):
        raise ValueError("reviewed answer needs one boolean ASK or SELECT row list")
    if any(not key.strip() for row in expected.rows or () for key in row):
        raise ValueError("reviewed SELECT row needs nonempty variable names")


def _question(raw: dict[str, Any]) -> CompetencyQuestion:
    try:
        question = decode_cq_rows((raw,))[0]
    except (TypeError, ValueError) as exc:
        if isinstance(raw, dict) and "expected" in raw:
            _expected(raw["expected"])
        raise ValueError(f"invalid CQ record: {exc}") from exc
    if question.expected is not None:
        _validate_expected(question.expected)
    return question


def _required_expected(raw: object) -> ExpectedAnswer:
    expected = _expected(raw)
    if expected is None:
        raise ValueError("reviewed answer is missing")
    return expected


def _current_sample_answers(raw: object) -> dict[str, ExpectedAnswer]:
    if not isinstance(raw, dict):
        raise TypeError("current_sample_expectations must be an object keyed by CQ ID")
    result: dict[str, ExpectedAnswer] = {}
    for cq_id, answer in raw.items():
        if not isinstance(cq_id, str) or not cq_id.strip():
            raise ValueError("current-sample CQ ID must be nonempty")
        try:
            result[cq_id] = _required_expected(answer)
        except ValueError as exc:
            raise ValueError(f"{cq_id}: invalid current-sample answer: {exc}") from exc
    return result


def _candidate_hashes(
    base: Path, raw: object, modules: list[dict[str, Any]]
) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise TypeError("candidate_source_hashes must map relative paths to SHA-256")
    hashes: dict[str, str] = {}
    local_paths = {
        str(item.get("source_id", item["path"])): str(item["path"]) for item in modules
    }
    for path, sha256 in raw.items():
        if not isinstance(path, str) or not isinstance(sha256, str):
            raise TypeError("candidate source path and SHA-256 must be strings")
        content = read_local_bytes(base, local_paths.get(path, path))
        if digest(content) != sha256:
            raise InvalidRequest(
                f"SHA-256 mismatch for candidate source: {path}",
                code="validation.local.candidate_hash_mismatch",
            )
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
        current_sample_expectations=(
            _current_sample_answers(job["current_sample_expectations"])
            if "current_sample_expectations" in job
            else None
        ),
        policy=validated_policy(job.get("policy", {})),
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
            base, job.get("candidate_source_hashes", {}), job["modules"]
        ),
        candidate_shape_modules=tuple(
            _rdf(base, item) for item in job.get("candidate_shape_modules", [])
        ),
    )
