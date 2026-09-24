"""Validate a pinned local ontology bundle using the shared WP10 checker.

Usage: python scripts/check_datamodel.py job.json
All RDF paths in job.json are relative to its directory and carry SHA-256 digests.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from datamodel_workflow.validation import (  # noqa: E402, RUF100
    CompetencyQuestion,
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    RdfTerm,
    RegressionFixture,
    ValidationInput,
    ValidationPolicy,
    run_check,
)
from datamodel_workflow.validation.identity import digest  # noqa: E402, RUF100


def _local_bytes(base: Path, name: str) -> bytes:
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
        path=str(raw["path"]),
        content=_local_bytes(base, str(raw["path"])),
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


def _candidate_hashes(base: Path, raw: object) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise TypeError("candidate_source_hashes must map relative paths to SHA-256")
    hashes: dict[str, str] = {}
    for path, sha256 in raw.items():
        if not isinstance(path, str) or not isinstance(sha256, str):
            raise TypeError("candidate source path and SHA-256 must be strings")
        content = _local_bytes(base, path)
        if digest(content) != sha256:
            raise ValueError(f"SHA-256 mismatch for candidate source: {path}")
        hashes[path] = sha256
    return hashes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "job", type=Path, help="JSON input with exact local artifact hashes"
    )
    args = parser.parse_args(argv)
    try:
        job = json.loads(args.job.read_text(encoding="utf-8"))
        base = args.job.resolve().parent
        value = ValidationInput(
            closure_sha256=job["closure_sha256"],
            modules=tuple(_rdf(base, item) for item in job["modules"]),
            abox=_rdf(base, job["abox"]),
            shapes=_rdf(base, job["shapes"]) if job.get("shapes") else None,
            cqs=tuple(_question(item) for item in job.get("cqs", [])),
            policy=ValidationPolicy(**job.get("policy", {})),
            owned_terms=tuple(job.get("owned_terms", [])),
            unconstrained_terms=job.get("unconstrained_terms", {}),
            manifest_json=_local_bytes(base, job["manifest_path"])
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
                    content=_local_bytes(base, item["path"]),
                    sha256=item["sha256"],
                )
                for module_id, item in job.get("cq_catalogues", {}).items()
            },
            candidate_tree_sha256=job.get("candidate_tree_sha256"),
            candidate_owned_paths=tuple(job.get("candidate_owned_paths", [])),
            candidate_source_hashes=_candidate_hashes(
                base, job.get("candidate_source_hashes", {})),
            candidate_shape_modules=tuple(
                _rdf(base, item) for item in job.get("candidate_shape_modules", [])
            ),
        )
        report = run_check(value)
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(
        json.dumps(
            {**asdict(report), "blocking": report.blocking},
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if report.blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
