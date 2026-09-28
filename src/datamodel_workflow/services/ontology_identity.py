from __future__ import annotations

from .. import branch_storage
from ..github_io import (
    _get_processed_ontology_content,
    build_scoped_tag_name,
)
from ..ontology_file_manifest import generation_context_entry
from ..ontology_refs import (
    OntologyIdentity,
    OntologyVersionIdentity,
    build_ontology_ref,
)


def build_tag_ontology_ref(
    branch_context: branch_storage.BranchContext,
    ontology_version: str,
    ttl_content: str,
):
    context_entry = generation_context_entry()
    return build_ontology_ref(
        ref_type="tag",
        ref_name=build_scoped_tag_name(branch_context.branch_slug, ontology_version),
        ttl_content=ttl_content,
        base_ref_name=branch_context.github_branch,
        file_path=context_entry.processed_path,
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
            raise ValueError("An ontology identity or ontology version is required.")
        ontology_identity = OntologyVersionIdentity(
            branch=branch
            or (branch_context.branch_slug if branch_context is not None else "main"),
            version=ontology_version,
        )
    elif (
        branch is not None
        and branch_storage.normalize_branch_slug(branch) != ontology_identity.branch
    ):
        raise ValueError("Branch conflicts with the supplied ontology identity.")
    if branch_context is None:
        branch_context = await branch_storage.resolve_branch_context(
            ontology_identity.branch
        )
    if branch_context.branch_slug != ontology_identity.branch:
        raise ValueError(
            "Branch context conflicts with the supplied ontology identity."
        )
    ttl_content = _get_processed_ontology_content(
        ontology_identity.version,
        branch_slug=branch_context.branch_slug,
        processed_path=generation_context_entry().processed_path,
    )
    if not ttl_content.strip():
        raise ValueError(
            "Resolved ontology content is empty for "
            f"branch={ontology_identity.branch!r} "
            f"version={ontology_identity.version!r}."
        )
    return OntologyIdentity(
        version_identity=ontology_identity,
        github_branch=branch_context.github_branch,
        ttl_content=ttl_content,
        ref=build_tag_ontology_ref(
            branch_context, ontology_identity.version, ttl_content
        ),
    )
