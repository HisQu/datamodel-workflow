"""Public snapshot closure and read-only core preview projections."""

from typing import Literal

from pydantic import BaseModel

from .ontology_responses import OntologyViewerModel
from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest


class SnapshotView(BaseModel):
    closure_sha256: str
    manifest: SnapshotManifest
    freshness: Literal["verified", "stale", "historical"]
    warnings: list[str]


class CorePreviewDisabled(BaseModel):
    success: Literal[True]
    enabled: Literal[False]


class CorePreviewModule(BaseModel):
    id: str
    ontology_iri: str
    repository: str
    path: str
    commit_sha: str
    ttl_sha256: str
    source_role: Literal["owned", "imported", "unclassified"]
    read_only: Literal[True]


class CorePreviewSelection(BaseModel):
    module_id: str
    model: OntologyViewerModel
    raw_ttl: str


class CorePreviewEnabled(BaseModel):
    success: Literal[True]
    enabled: Literal[True]
    closure_sha256: str
    freshness: Literal["verified", "stale", "historical"]
    modules: list[CorePreviewModule]
    selected: CorePreviewSelection


# OpenAPI discriminator mappings use strings. Keep the wire's literal boolean
# as a union discriminant rather than generating the string "True"/"False".
type CorePreviewResponse = CorePreviewEnabled | CorePreviewDisabled
