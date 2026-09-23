"""Immutable source inputs and the canonical snapshot manifest."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..projects.config import SourcePath, StableId
from ..text_references import TextSha256

Sha1 = Annotated[str, Field(pattern=r"^[0-9a-f]{40}$", strict=True)]
ArtifactRole = Literal["shapes", "cqs", "cq_fixtures", "guidelines", "labels"]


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

    @field_validator("ontology_iri")
    @classmethod
    def absolute_iri(cls, value: str) -> str:
        return _iri(value)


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
            self.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()
