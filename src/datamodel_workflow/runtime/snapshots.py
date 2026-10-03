"""Compose snapshot I/O for retained consumers after runtime configuration loads.

The reusable resolver has no environment or connection bootstrap. This boundary
shares one bounded Mongo pool per process; API and workers use the same database.
"""

from __future__ import annotations


import hashlib
from dataclasses import dataclass
from collections.abc import Mapping
from threading import Lock
from typing import Any

import requests
from pymongo import MongoClient

from datamodel_workflow.runtime.settings.deployment import load_database_settings
from datamodel_workflow.datamodel.snapshots.builder import SnapshotBuild
from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolver
from datamodel_workflow.core.errors import (
    IntegrityViolation,
)
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ContentInput,
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)
from datamodel_workflow.datamodel.validation.catalogue import parse_cq_catalogue
from datamodel_workflow.datamodel.validation.identity import report_identity
from ..runtime.snapshot_content_cache import MongoSnapshotCache
from .snapshot_http_rdf import fetch_http_rdf
from .bounded_execution import run_bounded
from .github_auth import get_github_read_headers
from ..runtime.snapshot_source import SnapshotSource

_lock = Lock()
_client: MongoClient[dict[str, Any]] | None = None
_source: SnapshotSource | None = None


def _github_request(url: str, headers: Mapping[str, str]) -> requests.Response:
    return requests.get(
        url,
        headers={**get_github_read_headers(), **headers},
        timeout=(5, 30),
        allow_redirects=False,
    )


def get_snapshot_source() -> SnapshotSource:
    """Construct lazily so importing application configuration performs no I/O."""
    global _client, _source
    with _lock:
        if _source is None:
            settings = load_database_settings()
            if settings.uri is None:
                raise RuntimeError(
                    "MONGO_URI is required for the shared snapshot cache."
                )
            _client = MongoClient(
                settings.uri.get_secret_value(),
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000,
                socketTimeoutMS=30000,
                maxPoolSize=10,
                tz_aware=True,
            )
            database = _client[settings.name]
            cache = MongoSnapshotCache(
                refs=database["dmw_snapshot_refs"],
                blobs=database["dmw_snapshot_blobs"],
                manifests=database["dmw_snapshot_manifests"],
            )
            from .demo import REPOSITORY, demo_root
            from .demo_sources.git import LocalGitSnapshotSource

            root = demo_root()
            _source = (
                LocalGitSnapshotSource(cache, root, REPOSITORY)
                if root is not None
                else SnapshotSource(cache, _github_request)
            )
        return _source


def close_snapshot_source() -> None:
    global _client, _source
    with _lock:
        if _client is not None:
            _client.close()
        _client = None
        _source = None


_EMPTY_ABOX = b""


@dataclass(frozen=True)
class SnapshotArtifacts:
    base: ValidationInput
    shapes: tuple[RdfInput, ...]
    guidelines: str


def load_snapshot_artifacts(
    resolver: SnapshotResolver,
    build: SnapshotBuild,
    *,
    policy: ValidationPolicy,
) -> SnapshotArtifacts:
    """Load exact configured artifacts; the calling workflow supplies check policy."""
    modules: list[RdfInput] = []
    shapes: list[RdfInput] = []
    catalogues: dict[str, ContentInput] = {}
    cqs: list[CompetencyQuestion] = []
    guidelines: list[str] = []
    for module in build.manifest.modules:
        content = resolver.read_manifest_source(module.tbox)
        modules.append(
            RdfInput(
                module.tbox.path,
                content,
                module.tbox.sha256,
            )
        )
        for artifact in module.artifacts:
            source = artifact.source
            content = resolver.read_manifest_source(source)
            if artifact.role == "shapes":
                shapes.append(RdfInput(source.path, content, source.sha256))
            elif artifact.role == "cqs":
                if module.module_id in catalogues:
                    raise IntegrityViolation(
                        f"multiple CQ catalogues for {module.module_id}"
                    )
                catalogues[module.module_id] = ContentInput(
                    source.path,
                    content,
                    source.sha256,
                )
                cqs.extend(parse_cq_catalogue(content, module.module_id))
            elif artifact.role == "guidelines":
                guidelines.append(content.decode("utf-8"))
    modules.extend(
        RdfInput(*item) for item in resolver.dependency_inputs(build.manifest)
    )
    base = ValidationInput(
        closure_sha256=build.closure_sha256,
        modules=tuple(modules),
        abox=RdfInput(
            "@pinned/empty-abox.ttl",
            _EMPTY_ABOX,
            hashlib.sha256(_EMPTY_ABOX).hexdigest(),
        ),
        shapes=None,
        cqs=tuple(cqs),
        policy=policy,
        manifest_json=build.manifest.model_dump_json().encode("utf-8"),
        cq_catalogues=catalogues,
    )
    report_identity(base)
    return SnapshotArtifacts(base, tuple(shapes), "\n\n".join(guidelines))


def snapshot_resolver(source: SnapshotSource) -> SnapshotResolver:
    """Supply the shared storage and bounded public HTTP adapter explicitly."""
    return SnapshotResolver(
        source,
        content_store=source.cache,
        linked_data_reader=fetch_http_rdf,
        bounded_executor=run_bounded,
    )
