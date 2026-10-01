"""Compose snapshot I/O for retained consumers after runtime configuration loads.

The reusable resolver has no environment or connection bootstrap. This boundary
shares one bounded Mongo pool per process; API and workers use the same database.
"""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import asyncio
import hashlib
from dataclasses import dataclass
from collections.abc import Callable, Mapping
from threading import Lock
from typing import Any

import requests
from pymongo import MongoClient

from ..application_settings import load_database_settings
from ..datamodel_snapshots.builder import SnapshotBuild
from ..datamodel_snapshots.config import SnapshotCatalog
from ..datamodel_snapshots.resolver import SnapshotResolver
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.validation.models import (
    CompetencyQuestion,
    ContentInput,
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)
from ..validation.catalogue import parse_cq_catalogue
from ..validation.identity import report_identity
from ..datamodel_snapshots.content_cache import MongoSnapshotCache
from .github_auth import get_github_read_headers
from ..datamodel_snapshots.source import SnapshotSource
from ..threads.cq.catalogue import CatalogueCQModule, PinnedCQCatalogue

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
            _source = SnapshotSource(cache, _github_request)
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


async def load_cq_catalogue(
    closure_sha256: str | None,
    module_ids: tuple[str, ...] | None,
    *,
    catalog: SnapshotCatalog | None,
    source_factory: Callable[[], SnapshotSource],
) -> PinnedCQCatalogue:
    """Read only authorized CQ blobs from one installed or cached exact closure."""
    if catalog is None:
        raise RuntimeError("snapshot catalog is not configured")
    if module_ids is not None and (
        not module_ids or len(set(module_ids)) != len(module_ids)
    ):
        raise InvalidRequest(
            "select distinct CQ catalogue modules",
            code="cq.catalogue.modules_duplicate",
        )

    def read() -> PinnedCQCatalogue:
        resolver = SnapshotResolver(source_factory(), bounded_executor=run_bounded)
        if closure_sha256 is None:
            manifest = resolver.resolve(
                root_module_ids=catalog.root_module_ids,
                modules=catalog.modules,
                import_map=catalog.import_map,
                linked_data_policy=catalog.linked_data,
            ).build.manifest
        else:
            cached = resolver.cache.get_manifest(closure_sha256)
            if cached is None or cached.closure_sha256 != closure_sha256:
                raise ResourceNotFound("snapshot not found for project")
            manifest = cached
        if not catalog.allows_manifest(manifest):
            raise ResourceNotFound("snapshot not found for project")
        available = {module.module_id: module for module in manifest.modules}
        if module_ids is not None and any(
            module_id not in available for module_id in module_ids
        ):
            raise ResourceNotFound(
                "CQ catalogue module is not in the selected snapshot"
            )
        selected = (
            tuple(available[module_id] for module_id in module_ids)
            if module_ids is not None
            else manifest.modules
        )
        modules: list[CatalogueCQModule] = []
        for module in selected:
            artifacts = tuple(
                artifact.source
                for artifact in module.artifacts
                if artifact.role == "cqs"
            )
            if len(artifacts) > 1:
                raise IntegrityViolation(
                    f"multiple CQ catalogues for {module.module_id}"
                )
            if not artifacts:
                if module_ids is not None:
                    raise ResourceNotFound(
                        f"CQ catalogue is unavailable for {module.module_id}"
                    )
                continue
            (source,) = artifacts
            questions = parse_cq_catalogue(
                resolver.read_manifest_source(source),
                module.module_id,
            )
            modules.append(CatalogueCQModule(module.module_id, source, questions))
        return PinnedCQCatalogue(manifest.closure_sha256, tuple(modules))

    return await asyncio.to_thread(read)
