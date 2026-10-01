"""Immutable source inputs and the canonical snapshot manifest."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..content_hash import json_sha256
from ..errors import IntegrityViolation
from ..projects.context import RefType, SourcePath, StableId
from ..text_references import TextSha256

Sha1 = Annotated[str, Field(pattern=r"^[0-9a-f]{40}$", strict=True)]
ArtifactRole = Literal["shapes", "cqs", "cq_fixtures", "guidelines", "labels", "build_provenance"]



@dataclass(frozen=True)
class SourceRequest:
    repository: str
    ref_type: RefType
    ref_name: str
    path: str


@dataclass(frozen=True)
class ArtifactRequest:
    role: ArtifactRole
    source: SourceRequest


@dataclass(frozen=True)
class ModuleRequest:
    module_id: str
    ontology_iri: str
    tbox: SourceRequest
    artifacts: tuple[ArtifactRequest, ...] = ()
    ontology_declarations: tuple[str, ...] | None = None


def validated_ontology_iri(value: str) -> str:
    parts = urlsplit(value)
    if (
        not value
        or value != value.strip()
        or any(character.isspace() for character in value)
        or parts.scheme not in {"http", "https"}
        or not parts.netloc
    ):
        raise ValueError("must be an absolute HTTP(S) IRI")
    return value


class SnapshotModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


def validate_ontology_declarations(
    ontology_iri: str, declarations: tuple[str, ...] | None,
) -> tuple[str, ...] | None:
    """Explicit file headers, not aliases or an assertion of ontology equivalence."""
    if declarations is None:
        return None
    if not declarations or len(set(declarations)) != len(declarations):
        raise ValueError("ontology declarations must be nonempty and distinct")
    if ontology_iri not in declarations:
        raise ValueError("ontology declarations must include the configured ontology IRI")
    for declaration in declarations:
        validated_ontology_iri(declaration)
    return tuple(sorted(declarations))


def git_blob_sha(content: bytes) -> str:
    """Git's SHA-1 identity for exact blob bytes."""
    return hashlib.sha1(f"blob {len(content)}\0".encode("ascii") + content).hexdigest()


def derived_result_sha256(
    closure_sha256: str, *, builder_version: str, config_sha256: str,
    input_hashes: Mapping[str, str],
) -> str:
    """Address a derived result by its complete caller-declared input hashes."""
    hashes = {"closure": closure_sha256, "config": config_sha256, **input_hashes}
    if not builder_version or builder_version != builder_version.strip():
        raise ValueError("builder_version must be nonempty and trimmed")
    if any(not key or key in {"closure", "config", "builder_version"} for key in input_hashes):
        raise ValueError("input_hashes contains a missing or reserved name")
    if any(not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None
           for value in hashes.values()):
        raise ValueError("all derived result input hashes must be lowercase SHA-256")
    return json_sha256({"builder_version": builder_version, "input_hashes": hashes})


class PinnedSource(SnapshotModel):
    """Exact bytes at an immutable Git repository revision."""

    repository: str
    commit_sha: Sha1
    path: SourcePath
    content: bytes
    expected_blob_sha: Sha1 | None = None

    @field_validator("repository")
    @classmethod
    def fully_qualified_repository(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value):
            raise ValueError("repository must be owner/repo")
        if any(part in {".", ".."} for part in value.split("/")):
            raise ValueError("repository must be owner/repo")
        return value


class ArtifactSource(SnapshotModel):
    role: ArtifactRole
    source: PinnedSource


class ModuleSource(SnapshotModel):
    module_id: StableId
    ontology_iri: str
    tbox: PinnedSource
    artifacts: tuple[ArtifactSource, ...] = ()
    ontology_declarations: tuple[str, ...] | None = None

    @field_validator("ontology_iri")
    @classmethod
    def absolute_iri(cls, value: str) -> str:
        return validated_ontology_iri(value)

    @model_validator(mode="after")
    def declared_identities(self) -> Self:
        validate_ontology_declarations(self.ontology_iri, self.ontology_declarations)
        return self


class ManifestSource(SnapshotModel):
    repository: str
    commit_sha: Sha1
    path: SourcePath
    sha256: TextSha256
    blob_sha: Sha1


class ManifestArtifact(SnapshotModel):
    role: ArtifactRole
    source: ManifestSource


class ManifestModule(SnapshotModel):
    module_id: StableId
    ontology_iri: str
    declaration_present: bool
    tbox: ManifestSource
    artifacts: tuple[ManifestArtifact, ...]
    ontology_declarations: tuple[str, ...] | None = None


class ImportEdge(SnapshotModel):
    module_id: StableId
    imported_iri: str
    target_module_id: StableId
    target_ontology_iri: str


class ManifestLinkedDocument(SnapshotModel):
    requested_url: str
    final_url: str
    media_type: str
    rdf_format: str
    raw_sha256: TextSha256
    canonical_sha256: TextSha256
    ontology_iris: tuple[str, ...]


class ManifestLinkedResolution(SnapshotModel):
    iri: str
    kind: Literal["term", "import"]
    status: Literal["resolved", "unresolved", "retrieval_failed", "unsupported"]
    document_sha256: TextSha256 | None
    target_ontology_iri: str | None = None
    detail: str


class ManifestLinkedGitEdge(SnapshotModel):
    source_final_url: str
    imported_iri: str
    target_module_id: StableId
    target_ontology_iri: str


class ManifestLinkedData(SnapshotModel):
    policy: dict[str, bool | int | float | dict[str, str]]
    discovery_version: str
    canonicalizer: str
    documents: tuple[ManifestLinkedDocument, ...]
    resolutions: tuple[ManifestLinkedResolution, ...]
    git_import_edges: tuple[ManifestLinkedGitEdge, ...] = ()


class SnapshotManifest(SnapshotModel):
    schema_version: Literal[1, 2] = 1
    root_module_ids: tuple[str, ...]
    modules: tuple[ManifestModule, ...]
    import_edges: tuple[ImportEdge, ...]
    linked_data: ManifestLinkedData | None = None

    @field_validator("schema_version", mode="before")
    @classmethod
    def integer_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema_version must be an integer")
        return value

    @model_validator(mode="after")
    def linked_data_version(self) -> Self:
        if (self.linked_data is None) != (self.schema_version == 1):
            raise ValueError("schema_version 2 requires linked_data; version 1 excludes it")
        return self

    @property
    def linked_source_hashes(self) -> dict[str, str]:
        """Canonical HTTP ontology identities, never repository file paths."""
        sources: dict[str, str] = {}
        if self.linked_data is not None:
            for item in self.linked_data.documents:
                prior = sources.setdefault(item.final_url, item.canonical_sha256)
                if prior != item.canonical_sha256:
                    raise IntegrityViolation(f"Conflicting linked source identity: {item.final_url}")
        return sources

    @property
    def ontology_source_hashes(self) -> dict[str, str]:
        """TBox source identities; linked URLs are read-only, not owned paths."""
        sources: dict[str, str] = {}
        def add(path: str, sha256: str) -> None:
            prior = sources.setdefault(path, sha256)
            if prior != sha256:
                raise IntegrityViolation(f"Conflicting ontology source identity: {path}")
        for module in self.modules:
            add(module.tbox.path, module.tbox.sha256)
        for path, sha256 in self.linked_source_hashes.items():
            add(path, sha256)
        return sources

    @property
    def closure_sha256(self) -> str:
        # Omitted declaration policy preserves existing schema-1 identities.
        return json_sha256(self.model_dump(mode="json", exclude_none=True))
