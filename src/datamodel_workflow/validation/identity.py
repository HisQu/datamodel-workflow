"""Exact input verification and derived report identity."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import asdict
from importlib.metadata import version

from pydantic import TypeAdapter
from rdflib import __version__ as rdflib_version

from ..content_hash import json_sha256
from ..datamodel_snapshots.models import SnapshotManifest, derived_result_sha256
from ..projects.context import SourcePath
from ..rdf import verify_file
from .models import ValidationInput

CHECKER_VERSION = "wp10-checker-8"


def tool_versions() -> dict[str, str]:
    """Actual installed engines are part of the derived evidence identity."""
    return {
        "checker": CHECKER_VERSION,
        "rdflib": rdflib_version,
        "pyshacl": version("pyshacl"),
    }


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def candidate_tree_identity(source_hashes: Mapping[str, str]) -> str:
    """Address the exact candidate source tree used by draft and publisher checks."""
    return json_sha256(dict(source_hashes))


def _verified_input_hashes(value: ValidationInput) -> dict[str, str]:
    if re.fullmatch(r"[0-9a-f]{64}", value.closure_sha256) is None:
        raise ValueError("closure_sha256 must be lowercase SHA-256")
    files = (
        *value.modules,
        value.abox,
        *((value.shapes,) if value.shapes else ()),
        *(fixture.abox for fixture in value.accepted_examples),
        *value.cq_catalogues.values(),
        *value.candidate_shape_modules,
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
    return hashes


def _verified_manifest(value: ValidationInput) -> SnapshotManifest | None:
    manifest = None
    if value.manifest_json is not None:
        manifest = SnapshotManifest.model_validate_json(value.manifest_json)
        if manifest.closure_sha256 != value.closure_sha256:
            raise ValueError("supplied closure hash differs from snapshot manifest")
        expected_modules = set(manifest.ontology_source_hashes.items())
        actual_modules = {(item.path, item.sha256) for item in value.modules}
        if value.candidate_tree_sha256 is None and expected_modules != actual_modules:
            raise ValueError("ontology module bytes differ from snapshot manifest")
        expected_shapes = {
            (artifact.source.path, artifact.source.sha256)
            for item in manifest.modules
            for artifact in item.artifacts
            if artifact.role == "shapes"
        }
        combined_sources = {
            (item.path, item.sha256) for item in value.candidate_shape_modules
        }
        if (
            value.candidate_tree_sha256 is None
            and value.candidate_shape_modules
            and combined_sources != expected_shapes
        ):
            raise ValueError("SHACL source members differ from snapshot manifest")
        if (
            value.shapes is not None
            and value.candidate_tree_sha256 is None
            and (value.shapes.path, value.shapes.sha256) not in expected_shapes
            and combined_sources != expected_shapes
        ):
            raise ValueError("SHACL bytes differ from snapshot manifest")
        for module_id, catalogue in value.cq_catalogues.items():
            pinned = {
                (artifact.source.path, artifact.source.sha256)
                for module in manifest.modules
                if module.module_id == module_id
                for artifact in module.artifacts
                if artifact.role == "cqs"
            }
            if value.candidate_tree_sha256 is None and (catalogue.path, catalogue.sha256) not in pinned:
                raise ValueError(
                    f"CQ catalogue bytes differ from snapshot manifest: {module_id}"
                )
    return manifest


def _verify_new_source_paths(paths: set[str], owned: tuple[str, ...], pinned_paths: set[str], role: str) -> None:
    if not paths <= set(owned):
        raise ValueError(f"new candidate {role} paths must be explicitly owned")
    for path in paths:
        if path in pinned_paths or path.startswith("@"):
            raise ValueError(f"new candidate {role} path conflicts with pinned or reserved source")
        try:
            TypeAdapter(SourcePath).validate_python(path)
        except ValueError as exc:
            raise ValueError(f"new candidate {role} path must be repository-relative") from exc


def _verify_candidate_sources(value: ValidationInput, manifest: SnapshotManifest | None, tree_sha256: str) -> None:
    if re.fullmatch(r"[0-9a-f]{64}", tree_sha256) is None:
        raise ValueError("candidate_tree_sha256 must be lowercase SHA-256")
    if manifest is None:
        raise ValueError("candidate checking requires a pinned base manifest")
    if len(set(value.candidate_owned_paths)) != len(value.candidate_owned_paths):
        raise ValueError("candidate owned paths must be unique")
    base_hashes = dict(manifest.ontology_source_hashes)
    editable_paths = {module.tbox.path for module in manifest.modules}
    editable_paths.update(artifact.source.path
                          for module in manifest.modules for artifact in module.artifacts
                          if artifact.role in {"shapes", "cqs"})
    base_hashes.update({artifact.source.path: artifact.source.sha256
                        for module in manifest.modules for artifact in module.artifacts
                        if artifact.role in {"shapes", "cqs"}})
    pinned_paths = set(base_hashes) | {
        artifact.source.path for module in manifest.modules
        for artifact in module.artifacts
    }
    shape_paths = {
        artifact.source.path for module in manifest.modules
        for artifact in module.artifacts if artifact.role == "shapes"
    }
    cq_paths = {
        artifact.source.path for module in manifest.modules
        for artifact in module.artifacts if artifact.role == "cqs"
    }
    new_shape_paths = {item.path for item in value.candidate_shape_modules} - shape_paths
    _verify_new_source_paths(new_shape_paths, value.candidate_owned_paths, pinned_paths, "shape")
    new_cq_paths = {item.path for item in value.cq_catalogues.values()} - cq_paths
    _verify_new_source_paths(new_cq_paths, value.candidate_owned_paths, pinned_paths, "CQ")
    if not set(value.candidate_owned_paths) <= editable_paths | new_shape_paths | new_cq_paths:
        raise ValueError("candidate owned paths must be editable Git sources or new shape files")
    candidate_hash = candidate_tree_identity(value.candidate_source_hashes)
    if candidate_hash != value.candidate_tree_sha256:
        raise ValueError("candidate source hashes differ from source-tree identity")
    _verify_candidate_bytes(value, manifest, base_hashes, shape_paths, new_shape_paths)


def _verify_candidate_bytes(
    value: ValidationInput, manifest: SnapshotManifest, base_hashes: Mapping[str, str],
    shape_paths: set[str], new_shape_paths: set[str],
) -> None:
    actual_hashes = {item.path: item.sha256 for item in value.modules}
    actual_hashes.update({item.path: item.sha256 for item in value.cq_catalogues.values()})
    actual_hashes.update({item.path: item.sha256 for item in value.candidate_shape_modules})
    if value.shapes is not None and value.shapes.path in value.candidate_source_hashes:
        actual_hashes[value.shapes.path] = value.shapes.sha256
    module_paths = set(manifest.ontology_source_hashes)
    if {item.path for item in value.modules} != module_paths:
        raise ValueError("candidate module paths differ from pinned base")
    if {item.path for item in value.candidate_shape_modules} != shape_paths | new_shape_paths:
        raise ValueError("candidate shape source paths differ from pinned base")
    for module in manifest.modules:
        cq_paths = {artifact.source.path for artifact in module.artifacts
                    if artifact.role == "cqs"}
        candidate_catalogue = value.cq_catalogues.get(module.module_id)
        if cq_paths and (candidate_catalogue is None
                         or candidate_catalogue.path not in cq_paths):
            raise ValueError(f"candidate CQ path differs from pinned base: {module.module_id}")
    if dict(value.candidate_source_hashes) != actual_hashes:
        raise ValueError("checked source bytes differ from candidate source tree")
    for path, expected in base_hashes.items():
        if path not in value.candidate_source_hashes:
            raise ValueError(f"candidate source tree omits pinned source: {path}")
        if path not in value.candidate_owned_paths and value.candidate_source_hashes[path] != expected:
            raise ValueError(f"non-owned source changed: {path}")



def report_identity(
    value: ValidationInput,
    versions: Mapping[str, str] | None = None,
) -> tuple[str, dict[str, str]]:
    hashes = _verified_input_hashes(value)
    manifest = _verified_manifest(value)
    if value.manifest_json is not None:
        hashes["@manifest"] = digest(value.manifest_json)
    if value.candidate_tree_sha256 is not None:
        _verify_candidate_sources(value, manifest, value.candidate_tree_sha256)
        hashes["@candidate_tree"] = value.candidate_tree_sha256

    recorded_versions = dict(versions if versions is not None else tool_versions())
    contract = {
        "tool_versions": recorded_versions,
        "policy": asdict(value.policy),
        "cqs": [asdict(cq) for cq in value.cqs],
        "owned_terms": sorted(value.owned_terms),
        "unconstrained_terms": dict(sorted(value.unconstrained_terms.items())),
        "shapes_origin": value.shapes_origin,
        "shapes_review_revision": value.shapes_review_revision,
        "candidate_owned_paths": value.candidate_owned_paths,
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
    if value.current_sample_expectations is not None:
        contract["current_sample_expectations"] = {
            key: asdict(expected)
            for key, expected in sorted(value.current_sample_expectations.items())
        }
    config_sha256 = digest(
        json.dumps(
            contract, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    )
    return derived_result_sha256(
        value.closure_sha256,
        builder_version=recorded_versions["checker"],
        config_sha256=config_sha256,
        input_hashes=hashes,
    ), hashes
