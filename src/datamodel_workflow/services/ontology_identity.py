from __future__ import annotations

from .. import branch_storage
from ..github_io import (
    ONTOLOGY_TTL_PROCESSED,
    _get_processed_ontology_content,
    build_scoped_tag_name,
)
from ..ontology_refs import OntologyIdentity, build_ontology_ref


def build_tag_ontology_ref(
    branch_context: branch_storage.BranchContext,
    ontology_version: str,
    ttl_content: str,
):
    return build_ontology_ref(
        ref_type="tag",
        ref_name=build_scoped_tag_name(branch_context.branch_slug, ontology_version),
        ttl_content=ttl_content,
        base_ref_name=branch_context.github_branch,
        file_path=ONTOLOGY_TTL_PROCESSED,
    )


async def resolve_tag_ontology_identity(
    *,
    ontology_version: str,
    branch: str | None = None,
    branch_context: branch_storage.BranchContext | None = None,
) -> OntologyIdentity:
    if branch_context is None:
        branch_context = await branch_storage.resolve_branch_context(branch)
    ttl_content = _get_processed_ontology_content(
        ontology_version,
        branch_slug=branch_context.branch_slug,
    )
    if not ttl_content.strip():
        raise ValueError(
            "Resolved ontology content is empty for "
            f"branch={branch_context.branch_slug!r} version={ontology_version!r}."
        )
    return OntologyIdentity(
        branch_slug=branch_context.branch_slug,
        github_branch=branch_context.github_branch,
        version=ontology_version,
        ttl_content=ttl_content,
        ref=build_tag_ontology_ref(branch_context, ontology_version, ttl_content),
    )
