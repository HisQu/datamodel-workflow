from __future__ import annotations

import hashlib
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .github_io import (
    ONTOLOGY_REPO_NAME,
    build_scoped_tag_name,
    normalize_ontology_version,
)
from .ontology_file_manifest import generation_context_entry


DEFAULT_ONTOLOGY_FAMILY_ID = "HisQu/Ontology-Development"


class OntologyVersionIdentity(BaseModel):
    """Canonical branch and version pair used throughout DMW requests."""

    branch: str
    version: str

    @field_validator("branch", mode="before")
    @classmethod
    def _normalize_branch(cls, value: str) -> str:
        from .branch_storage import normalize_branch_slug

        return normalize_branch_slug(value)

    @model_validator(mode="after")
    def _normalize_version(self):
        self.version = normalize_ontology_version(self.branch, self.version)
        return self

    @property
    def tag_name(self) -> str:
        return build_scoped_tag_name(self.branch, self.version)


class OntologyRef(BaseModel):
    repo: str
    ref_type: Literal["branch", "tag", "commit"]
    ref_name: str
    base_ref_name: Optional[str] = None
    commit_sha: Optional[str] = None
    file_path: str = Field(
        default_factory=lambda: generation_context_entry().processed_path
    )
    ttl_sha256: Optional[str] = None
    ontology_family_id: str = DEFAULT_ONTOLOGY_FAMILY_ID

    @field_validator("repo", "ref_name", "file_path", "ontology_family_id")
    @classmethod
    def _require_text(cls, value: str) -> str:
        normalized = str(value or "").strip()
        if not normalized:
            raise ValueError("Ontology ref fields must not be empty.")
        return normalized

    @field_validator("base_ref_name", "commit_sha", "ttl_sha256")
    @classmethod
    def _empty_to_none(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        normalized = str(value).strip()
        return normalized or None


class OntologyIdentity(BaseModel):
    version_identity: OntologyVersionIdentity
    github_branch: str
    ttl_content: str
    ref: OntologyRef

    @property
    def branch_slug(self) -> str:
        return self.version_identity.branch

    @property
    def version(self) -> str:
        return self.version_identity.version


def ttl_sha256(ttl_content: str) -> str:
    return hashlib.sha256((ttl_content or "").encode("utf-8")).hexdigest()


def build_ontology_ref(
    *,
    ref_type: Literal["branch", "tag", "commit"],
    ref_name: str,
    ttl_content: str,
    base_ref_name: Optional[str] = None,
    commit_sha: Optional[str] = None,
    repo_name: Optional[str] = None,
    file_path: str | None = None,
    ontology_family_id: str = DEFAULT_ONTOLOGY_FAMILY_ID,
) -> OntologyRef:
    repo = repo_name or ONTOLOGY_REPO_NAME or DEFAULT_ONTOLOGY_FAMILY_ID
    if "/" not in repo:
        repo = f"HisQu/{repo}"
    return OntologyRef(
        repo=repo,
        ref_type=ref_type,
        ref_name=ref_name,
        base_ref_name=base_ref_name,
        commit_sha=commit_sha,
        file_path=file_path or generation_context_entry().processed_path,
        ttl_sha256=ttl_sha256(ttl_content),
        ontology_family_id=ontology_family_id,
    )
