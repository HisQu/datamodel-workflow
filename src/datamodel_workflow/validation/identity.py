"""Exact input verification and derived report identity."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict
from importlib.metadata import version
from collections.abc import Mapping

from rdflib import __version__ as rdflib_version

from ..datamodel_snapshots.models import SnapshotManifest, derived_result_sha256
from .models import ContentInput, RdfInput, ValidationInput

CHECKER_VERSION = "wp10-checker-2"


def tool_versions() -> dict[str, str]:
    """Actual installed engines are part of the derived evidence identity."""
    return {
        "checker": CHECKER_VERSION,
        "rdflib": rdflib_version,
        "pyshacl": version("pyshacl"),
    }


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def verify_file(value: RdfInput | ContentInput) -> None:
    if not value.path or value.path != value.path.strip():
        raise ValueError("RDF input path must be nonempty and trimmed")
    if digest(value.content) != value.sha256:
        raise ValueError(f"SHA-256 mismatch for {value.path}")
    if isinstance(value, RdfInput) and value.format not in {"turtle", "nt"}:
        raise ValueError(f"unsupported offline RDF format for {value.path}")


def report_identity(
    value: ValidationInput,
    versions: Mapping[str, str] | None = None,
) -> tuple[str, dict[str, str]]:
    if re.fullmatch(r"[0-9a-f]{64}", value.closure_sha256) is None:
        raise ValueError("closure_sha256 must be lowercase SHA-256")
    files = (
        *value.modules,
        value.abox,
        *((value.shapes,) if value.shapes else ()),
        *(fixture.abox for fixture in value.accepted_examples),
        *value.cq_catalogues.values(),
    )
    hashes: dict[str, str] = {}
    for item in files:
        verify_file(item)
        if item.path in hashes:
            raise ValueError(f"duplicate RDF input path: {item.path}")
        hashes[item.path] = item.sha256
    if any(len(item.content) > 2_000_000 for item in value.cq_catalogues.values()):
        raise ValueError("CQ catalogue exceeds 2 MB")
    if sum(len(item.content) for item in value.cq_catalogues.values()) > 4_000_000:
        raise ValueError("combined CQ catalogues exceed 4 MB")
    if not value.modules:
        raise ValueError("at least one pinned ontology module is required")
    if len({cq.cq_id for cq in value.cqs}) != len(value.cqs):
        raise ValueError("duplicate CQ identity")
    if len({fixture.fixture_id for fixture in value.accepted_examples}) != len(
        value.accepted_examples
    ):
        raise ValueError("duplicate regression fixture identity")
    if value.manifest_json is not None:
        manifest = SnapshotManifest.model_validate_json(value.manifest_json)
        if manifest.closure_sha256 != value.closure_sha256:
            raise ValueError("supplied closure hash differs from snapshot manifest")
        expected_modules = {
            (item.tbox.path, item.tbox.sha256) for item in manifest.modules
        }
        actual_modules = {(item.path, item.sha256) for item in value.modules}
        if expected_modules != actual_modules:
            raise ValueError("ontology module bytes differ from snapshot manifest")
        if value.shapes is not None:
            expected_shapes = {
                (artifact.source.path, artifact.source.sha256)
                for item in manifest.modules
                for artifact in item.artifacts
                if artifact.role == "shapes"
            }
            if (value.shapes.path, value.shapes.sha256) not in expected_shapes:
                raise ValueError("SHACL bytes differ from snapshot manifest")
        for module_id, catalogue in value.cq_catalogues.items():
            pinned = {
                (artifact.source.path, artifact.source.sha256)
                for module in manifest.modules
                if module.module_id == module_id
                for artifact in module.artifacts
                if artifact.role == "cqs"
            }
            if (catalogue.path, catalogue.sha256) not in pinned:
                raise ValueError(
                    f"CQ catalogue bytes differ from snapshot manifest: {module_id}"
                )
        hashes["@manifest"] = digest(value.manifest_json)

    contract = {
        "tool_versions": dict(versions if versions is not None else tool_versions()),
        "policy": asdict(value.policy),
        "cqs": [asdict(cq) for cq in value.cqs],
        "owned_terms": sorted(value.owned_terms),
        "unconstrained_terms": dict(sorted(value.unconstrained_terms.items())),
        "shapes_origin": value.shapes_origin,
        "shapes_review_revision": value.shapes_review_revision,
        "accepted_examples": [
            {
                "fixture_id": fixture.fixture_id,
                "reviewed_revision": fixture.reviewed_revision,
                "expected_by_cq": {
                    key: asdict(expected)
                    for key, expected in sorted(fixture.expected_by_cq.items())
                },
            }
            for fixture in value.accepted_examples
        ],
    }
    config_sha256 = digest(
        json.dumps(
            contract, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    )
    return derived_result_sha256(
        value.closure_sha256,
        builder_version=CHECKER_VERSION,
        config_sha256=config_sha256,
        input_hashes=hashes,
    ), hashes
