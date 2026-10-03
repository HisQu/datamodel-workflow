"""Server-owned inventory for an explicitly configured snapshot closure."""

from __future__ import annotations

import re
from collections.abc import Mapping
from types import MappingProxyType
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from datamodel_workflow.datamodel.snapshots.models import (
    ManifestModule,
    PinnedSource,
    SnapshotManifest,
    validated_ontology_iri,
    validate_ontology_declarations,
)
from datamodel_workflow.datamodel.snapshots.ports import LinkedDataPolicy
from datamodel_workflow.datamodel.snapshots.models import ModuleRequest, SourceRequest


def allows_manifest_module(module: ManifestModule, configured: ModuleRequest) -> bool:
    """Match a historical module's declarations and source paths to its inventory."""
    if module.ontology_iri != configured.ontology_iri:
        return False
    if module.ontology_declarations != validate_ontology_declarations(
        configured.ontology_iri,
        configured.ontology_declarations,
    ):
        return False
    if (module.tbox.repository, module.tbox.path) != (
        configured.tbox.repository,
        configured.tbox.path,
    ):
        return False
    artifacts = {
        (artifact.role, artifact.source.repository, artifact.source.path)
        for artifact in configured.artifacts
    }
    return {
        (artifact.role, artifact.source.repository, artifact.source.path)
        for artifact in module.artifacts
    } == artifacts


class SnapshotCatalog(BaseModel):
    """No default inventory: unresolved production import pins stay disabled."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    root_module_ids: tuple[str, ...] = Field(min_length=1)
    modules: tuple[ModuleRequest, ...] = Field(min_length=1)
    import_map: Mapping[str, str] = Field(default_factory=dict)
    linked_data: LinkedDataPolicy = Field(default_factory=LinkedDataPolicy)

    @field_validator("linked_data", mode="before")
    @classmethod
    def normalize_document_sources(cls, value: object) -> object:
        if isinstance(value, dict) and isinstance(value.get("document_sources"), dict):
            return {
                **value,
                "document_sources": tuple(value["document_sources"].items()),
            }
        return value

    @field_serializer("linked_data")
    def serialize_linked_data(self, value: LinkedDataPolicy) -> Mapping[str, object]:
        return value.recorded_policy()

    @model_validator(mode="after")
    def validate_inventory(self) -> Self:
        by_id = {module.module_id: module for module in self.modules}
        if len(by_id) != len(self.modules):
            raise ValueError("snapshot module IDs must be unique")
        if len({module.ontology_iri for module in self.modules}) != len(self.modules):
            raise ValueError("snapshot ontology IRIs must be unique")
        if len(set(self.root_module_ids)) != len(self.root_module_ids):
            raise ValueError("snapshot root module IDs must be unique")
        for root in self.root_module_ids:
            if root not in by_id:
                raise ValueError(f"unknown snapshot root module '{root}'")
        for module in self.modules:
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", module.module_id):
                raise ValueError(f"invalid snapshot module ID '{module.module_id}'")
            validated_ontology_iri(module.ontology_iri)
            validate_ontology_declarations(
                module.ontology_iri, module.ontology_declarations
            )
            for item in (
                module.tbox,
                *(artifact.source for artifact in module.artifacts),
            ):
                self._validate_source(item)
        for requested, target in self.import_map.items():
            validated_ontology_iri(requested)
            validated_ontology_iri(target)
        object.__setattr__(self, "import_map", MappingProxyType(dict(self.import_map)))
        return self

    @field_serializer("import_map")
    def serialize_import_map(self, value: Mapping[str, str]) -> dict[str, str]:
        return dict(value)

    @staticmethod
    def _validate_source(source: SourceRequest) -> None:
        # Reuse the source path/repository rules from the pure model.
        PinnedSource(
            repository=source.repository,
            commit_sha="0" * 40,
            path=source.path,
            content=b"",
        )
        if not source.ref_name or source.ref_name != source.ref_name.strip():
            raise ValueError("snapshot source ref_name must be nonempty and trimmed")
        if source.ref_type == "commit" and not re.fullmatch(
            r"[0-9a-f]{40}", source.ref_name
        ):
            raise ValueError("snapshot commit ref_name must be a full lowercase SHA")

    def allows_manifest(self, manifest: SnapshotManifest) -> bool:
        """Authorize a historical manifest against this project's inventory."""
        if manifest.linked_data is not None and not self.linked_data.enabled:
            return False
        if manifest.linked_data is not None:
            documents = manifest.linked_data.documents
            if any(
                not item.final_url.startswith(("http://", "https://"))
                or not item.requested_url.startswith(("http://", "https://"))
                for item in documents
            ):
                return False
        if manifest.root_module_ids != tuple(sorted(self.root_module_ids)):
            return False
        allowed = {module.module_id: module for module in self.modules}
        if not manifest.modules or any(
            module.module_id not in allowed for module in manifest.modules
        ):
            return False
        for module in manifest.modules:
            configured = allowed[module.module_id]
            if not allows_manifest_module(module, configured):
                return False
        for edge in manifest.import_edges:
            if (
                self.import_map.get(edge.imported_iri, edge.imported_iri)
                != edge.target_ontology_iri
            ):
                return False
        if manifest.linked_data is not None:
            for resolution in manifest.linked_data.resolutions:
                if (
                    resolution.kind == "import"
                    and resolution.target_ontology_iri
                    != self.import_map.get(resolution.iri, resolution.iri)
                ):
                    return False
        return True
