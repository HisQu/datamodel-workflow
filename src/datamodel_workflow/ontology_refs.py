from __future__ import annotations

import hashlib
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from .github_io import ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED


DEFAULT_ONTOLOGY_FAMILY_ID = "HisQu/Ontology-Development"


class OntologyRef(BaseModel):
    repo: str
    ref_type: Literal["branch", "tag", "commit"]
    ref_name: str
    base_ref_name: Optional[str] = None
    commit_sha: Optional[str] = None
    file_path: str = ONTOLOGY_TTL_PROCESSED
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
    branch_slug: str
    github_branch: str
    version: str
    ttl_content: str
    ref: OntologyRef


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
    file_path: str = ONTOLOGY_TTL_PROCESSED,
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
        file_path=file_path,
        ttl_sha256=ttl_sha256(ttl_content),
        ontology_family_id=ontology_family_id,
    )
