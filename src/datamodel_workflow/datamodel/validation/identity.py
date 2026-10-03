"""Exact input verification and derived report identity."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import asdict
from importlib.metadata import version

from pydantic import TypeAdapter, ValidationError
from rdflib import __version__ as rdflib_version

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.datamodel.snapshots.models import (
    SnapshotManifest,
    derived_result_sha256,
)
from datamodel_workflow.core.context import SourcePath
from datamodel_workflow.rdf.graphs import verify_file
from datamodel_workflow.datamodel.validation.models import ValidationInput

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
        raise InvalidRequest(
            "closure_sha256 must be lowercase SHA-256",
            code="validation.input.closure_hash_invalid",
        )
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
            raise InvalidRequest(
                f"duplicate RDF input path: {item.path}",
                code="validation.input.path_duplicate",
            )
        hashes[item.path] = item.sha256
    if any(len(item.content) > 2_000_000 for item in value.cq_catalogues.values()):
        raise InvalidRequest(
            "CQ catalogue exceeds 2 MB", code="validation.input.catalogue_byte_limit"
        )
    if sum(len(item.content) for item in value.cq_catalogues.values()) > 4_000_000:
        raise InvalidRequest(
            "combined CQ catalogues exceed 4 MB",
            code="validation.input.catalogues_byte_limit",
        )
    if not value.modules:
        raise InvalidRequest(
            "at least one pinned ontology module is required",
            code="validation.input.ontology_required",
        )
    if len({cq.cq_id for cq in value.cqs}) != len(value.cqs):
        raise InvalidRequest(
            "duplicate CQ identity", code="validation.input.question_duplicate"
        )
    if len({fixture.fixture_id for fixture in value.accepted_examples}) != len(
        value.accepted_examples
    ):
        raise InvalidRequest(
            "duplicate regression fixture identity",
            code="validation.input.fixture_duplicate",
        )
    return hashes


def _verified_manifest(value: ValidationInput) -> SnapshotManifest | None:
    manifest = None
    if value.manifest_json is not None:
        try:
            manifest = SnapshotManifest.model_validate_json(value.manifest_json)
        except ValidationError as error:
            raise InvalidRequest(
                "Validation requires a valid snapshot manifest.",
                code="validation.manifest.invalid",
            ) from error
        if manifest.closure_sha256 != value.closure_sha256:
            raise InvalidRequest(
                "supplied closure hash differs from snapshot manifest",
                code="validation.manifest.closure_hash_mismatch",
            )
        expected_modules = set(manifest.ontology_source_hashes.items())
        actual_modules = {(item.path, item.sha256) for item in value.modules}
        if value.candidate_tree_sha256 is None and expected_modules != actual_modules:
            raise InvalidRequest(
                "ontology module bytes differ from snapshot manifest",
                code="validation.manifest.ontology_mismatch",
            )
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
            raise InvalidRequest(
                "SHACL source members differ from snapshot manifest",
                code="validation.manifest.shape_sources_mismatch",
            )
        if (
            value.shapes is not None
            and value.candidate_tree_sha256 is None
            and (value.shapes.path, value.shapes.sha256) not in expected_shapes
            and combined_sources != expected_shapes
        ):
            raise InvalidRequest(
                "SHACL bytes differ from snapshot manifest",
                code="validation.manifest.shapes_mismatch",
            )
        for module_id, catalogue in value.cq_catalogues.items():
            pinned = {
                (artifact.source.path, artifact.source.sha256)
                for module in manifest.modules
                if module.module_id == module_id
                for artifact in module.artifacts
                if artifact.role == "cqs"
            }
            if (
                value.candidate_tree_sha256 is None
                and (catalogue.path, catalogue.sha256) not in pinned
            ):
                raise InvalidRequest(
                    f"CQ catalogue bytes differ from snapshot manifest: {module_id}",
                    code="validation.manifest.catalogue_mismatch",
                )
    return manifest


def _verify_new_source_paths(
    paths: set[str], owned: tuple[str, ...], pinned_paths: set[str], role: str
) -> None:
    if not paths <= set(owned):
        raise InvalidRequest(
            f"new candidate {role} paths must be explicitly owned",
            code="validation.candidate.new_source_ownership_required",
        )
    for path in paths:
        if path in pinned_paths or path.startswith("@"):
            raise InvalidRequest(
                f"new candidate {role} path conflicts with pinned or reserved source",
                code="validation.candidate.new_source_path_conflict",
            )
        try:
            TypeAdapter(SourcePath).validate_python(path)
        except ValidationError as exc:
            raise InvalidRequest(
                f"new candidate {role} path must be repository-relative",
                code="validation.candidate.new_source_path_invalid",
            ) from exc


def _verify_candidate_sources(
    value: ValidationInput, manifest: SnapshotManifest | None, tree_sha256: str
) -> None:
    if re.fullmatch(r"[0-9a-f]{64}", tree_sha256) is None:
        raise InvalidRequest(
            "candidate_tree_sha256 must be lowercase SHA-256",
            code="validation.candidate.tree_hash_invalid",
        )
    if manifest is None:
        raise InvalidRequest(
            "candidate checking requires a pinned base manifest",
            code="validation.candidate.manifest_required",
        )
    if len(set(value.candidate_owned_paths)) != len(value.candidate_owned_paths):
        raise InvalidRequest(
            "candidate owned paths must be unique",
            code="validation.candidate.owned_path_duplicate",
        )
    base_hashes = dict(manifest.ontology_source_hashes)
    editable_paths = {module.tbox.path for module in manifest.modules}
    editable_paths.update(
        artifact.source.path
        for module in manifest.modules
        for artifact in module.artifacts
        if artifact.role in {"shapes", "cqs"}
    )
    base_hashes.update(
        {
            artifact.source.path: artifact.source.sha256
            for module in manifest.modules
            for artifact in module.artifacts
            if artifact.role in {"shapes", "cqs"}
        }
    )
    pinned_paths = set(base_hashes) | {
        artifact.source.path
        for module in manifest.modules
        for artifact in module.artifacts
    }
    shape_paths = {
        artifact.source.path
        for module in manifest.modules
        for artifact in module.artifacts
        if artifact.role == "shapes"
    }
    cq_paths = {
        artifact.source.path
        for module in manifest.modules
        for artifact in module.artifacts
        if artifact.role == "cqs"
    }
    new_shape_paths = {
        item.path for item in value.candidate_shape_modules
    } - shape_paths
    _verify_new_source_paths(
        new_shape_paths, value.candidate_owned_paths, pinned_paths, "shape"
    )
    new_cq_paths = {item.path for item in value.cq_catalogues.values()} - cq_paths
    _verify_new_source_paths(
        new_cq_paths, value.candidate_owned_paths, pinned_paths, "CQ"
    )
    if (
        not set(value.candidate_owned_paths)
        <= editable_paths | new_shape_paths | new_cq_paths
    ):
        raise InvalidRequest(
            "candidate owned paths must be editable Git sources or new shape files",
            code="validation.candidate.owned_path_not_editable",
        )
    candidate_hash = candidate_tree_identity(value.candidate_source_hashes)
    if candidate_hash != value.candidate_tree_sha256:
        raise InvalidRequest(
            "candidate source hashes differ from source-tree identity",
            code="validation.candidate.tree_hash_mismatch",
        )
    _verify_candidate_bytes(value, manifest, base_hashes, shape_paths, new_shape_paths)


def _verify_candidate_bytes(
    value: ValidationInput,
    manifest: SnapshotManifest,
    base_hashes: Mapping[str, str],
    shape_paths: set[str],
    new_shape_paths: set[str],
) -> None:
    actual_hashes = {item.path: item.sha256 for item in value.modules}
    actual_hashes.update(
        {item.path: item.sha256 for item in value.cq_catalogues.values()}
    )
    actual_hashes.update(
        {item.path: item.sha256 for item in value.candidate_shape_modules}
    )
    if value.shapes is not None and value.shapes.path in value.candidate_source_hashes:
        actual_hashes[value.shapes.path] = value.shapes.sha256
    module_paths = set(manifest.ontology_source_hashes)
    if {item.path for item in value.modules} != module_paths:
        raise InvalidRequest(
            "candidate module paths differ from pinned base",
            code="validation.candidate.module_paths_mismatch",
        )
    if {
        item.path for item in value.candidate_shape_modules
    } != shape_paths | new_shape_paths:
        raise InvalidRequest(
            "candidate shape source paths differ from pinned base",
            code="validation.candidate.shape_paths_mismatch",
        )
    for module in manifest.modules:
        cq_paths = {
            artifact.source.path
            for artifact in module.artifacts
            if artifact.role == "cqs"
        }
        candidate_catalogue = value.cq_catalogues.get(module.module_id)
        if cq_paths and (
            candidate_catalogue is None or candidate_catalogue.path not in cq_paths
        ):
            raise InvalidRequest(
                f"candidate CQ path differs from pinned base: {module.module_id}",
                code="validation.candidate.catalogue_path_mismatch",
            )
    if dict(value.candidate_source_hashes) != actual_hashes:
        raise InvalidRequest(
            "checked source bytes differ from candidate source tree",
            code="validation.candidate.source_hashes_mismatch",
        )
    for path, expected in base_hashes.items():
        if path not in value.candidate_source_hashes:
            raise InvalidRequest(
                f"candidate source tree omits pinned source: {path}",
                code="validation.candidate.pinned_source_missing",
            )
        if (
            path not in value.candidate_owned_paths
            and value.candidate_source_hashes[path] != expected
        ):
            raise InvalidRequest(
                f"non-owned source changed: {path}",
                code="validation.candidate.non_owned_source_changed",
            )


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
    return recorded_report_identity(value, recorded_versions, hashes), hashes


def recorded_report_identity(
    value: ValidationInput,
    recorded_versions: Mapping[str, str],
    hashes: Mapping[str, str],
) -> str:
    """Hash recorded facts without invoking today's validation or engine discovery."""
    contract = {
        "tool_versions": dict(recorded_versions),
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
    )
