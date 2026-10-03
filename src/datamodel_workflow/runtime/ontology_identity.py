"""Shared selection normalization for retained ontology runtime adapters."""

from __future__ import annotations

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.datamodel.sources.references import OntologyVersionIdentity


def coalesce_ontology_version_identity(
    *,
    ontology_identity: OntologyVersionIdentity | None = None,
    ontology_version: str | None = None,
    branch: str | None = None,
    branch_context: branch_storage.BranchContext | None = None,
) -> OntologyVersionIdentity:
    """Normalize retained loose selection fields at the runtime boundary."""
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
    if (
        branch_context is not None
        and branch_context.branch_slug != ontology_identity.branch
    ):
        raise InvalidRequest(
            "Branch context conflicts with the supplied ontology identity.",
            code="ontology.identity.context_conflict",
        )
    return ontology_identity
