from __future__ import annotations

from .ontology_identity import resolve_tag_ontology_identity


async def get_ontology_workspace_diagnostics(
    *,
    branch: str,
    ontology_version: str,
) -> dict:
    ontology_identity = await resolve_tag_ontology_identity(
        branch=branch,
        ontology_version=ontology_version,
    )
    from opa.rag.ontology_context import describe_ontology_workspace

    diagnostics = describe_ontology_workspace(
        ontology_ref=ontology_identity.ref.model_dump(),
        ontology_ttl=ontology_identity.ttl_content,
    )
    return {
        "success": True,
        "branch": ontology_identity.branch_slug,
        "ontology_version": ontology_identity.version,
        "ontology_ref": ontology_identity.ref.model_dump(),
        "diagnostics": diagnostics.model_dump(),
    }
