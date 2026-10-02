from __future__ import annotations

import asyncio

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from ..ontology_file_manifest import generation_context_entry
from .github import (
    ONTOLOGY_REPO_NAME,
    read_github_file_at_ref,
)
from ..ontology.ontology_versions import build_scoped_tag_name
from ..ontology.ontology_references import (
    OntologyIdentity,
    OntologyRef,
    OntologyVersionIdentity,
    build_ontology_ref,
)


def build_tag_ontology_ref(
    branch_context: branch_storage.BranchContext,
    ontology_version: str,
    ttl_content: str,
    commit_sha: str | None = None,
) -> OntologyRef:
    return build_ontology_ref(
        repo_name=ONTOLOGY_REPO_NAME,
        ref_type="tag",
        ref_name=build_scoped_tag_name(branch_context.branch_slug, ontology_version),
        ttl_content=ttl_content,
        base_ref_name=branch_context.github_branch,
        file_path=generation_context_entry().processed_path,
        commit_sha=commit_sha,
    )


async def resolve_tag_ontology_identity(
    *,
    ontology_identity: OntologyVersionIdentity | None = None,
    ontology_version: str | None = None,
    branch: str | None = None,
    branch_context: branch_storage.BranchContext | None = None,
) -> OntologyIdentity:
    if ontology_identity is None:
        if ontology_version is None:
            raise InvalidRequest(
                "An ontology identity or ontology version is required.",
                code="ontology.identity.selection_required",
            )
        ontology_identity = OntologyVersionIdentity(
            branch=branch
            or (branch_context.branch_slug if branch_context is not None else "main"),
            version=ontology_version,
        )
    elif (
        branch is not None
        and branch_storage.normalize_branch_slug(branch) != ontology_identity.branch
    ):
        raise InvalidRequest(
            "Branch conflicts with the supplied ontology identity.",
            code="ontology.identity.branch_conflict",
        )
    if branch_context is None:
        branch_context = await branch_storage.resolve_branch_context(
            ontology_identity.branch
        )
    if branch_context.branch_slug != ontology_identity.branch:
        raise InvalidRequest(
            "Branch context conflicts with the supplied ontology identity.",
            code="ontology.identity.context_conflict",
        )
    ttl_content, commit_sha, _ = await asyncio.to_thread(
        read_github_file_at_ref,
        ONTOLOGY_REPO_NAME,
        generation_context_entry().processed_path,
        ref_type="tag",
        ref_name=ontology_identity.tag_name,
    )
    if not ttl_content.strip():
        raise ResourceNotFound(
            "Resolved ontology content is empty for "
            f"branch={ontology_identity.branch!r} "
            f"version={ontology_identity.version!r}."
        )
    return OntologyIdentity(
        version_identity=ontology_identity,
        github_branch=branch_context.github_branch,
        ttl_content=ttl_content,
        ref=build_tag_ontology_ref(
            branch_context, ontology_identity.version, ttl_content, commit_sha
        ),
    )
