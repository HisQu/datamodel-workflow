"""Immutable source inputs and the canonical snapshot manifest."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Annotated, Literal, Mapping, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..projects.config import SourcePath, StableId
from ..text_references import TextSha256

Sha1 = Annotated[str, Field(pattern=r"^[0-9a-f]{40}$", strict=True)]
ArtifactRole = Literal["shapes", "cqs", "cq_fixtures", "guidelines", "labels", "build_provenance"]


def _iri(value: str) -> str:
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
        _iri(declaration)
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
    payload = json.dumps(
        {"builder_version": builder_version, "input_hashes": hashes},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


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
        return _iri(value)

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


class SnapshotManifest(SnapshotModel):
    schema_version: Literal[1] = 1
    root_module_ids: tuple[str, ...]
    modules: tuple[ManifestModule, ...]
    import_edges: tuple[ImportEdge, ...]

    @field_validator("schema_version", mode="before")
    @classmethod
    def integer_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema_version must be the integer 1")
        return value

    @property
    def closure_sha256(self) -> str:
        payload = json.dumps(
            # Omitted declaration policy preserves existing schema-1 identities.
            self.model_dump(mode="json", exclude_none=True),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()
