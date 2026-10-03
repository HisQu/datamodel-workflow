"""Compose the retained historical ontology API from its semantic owners."""

from fastapi import APIRouter, Depends
from ..http_transport.project_access import (
    ProjectAuthorizer,
    project_permission_dependency,
)
from ..projects.permissions import Permission

from .ontology_branches import create_ontology_branches_router
from .ontology_merge import create_ontology_merge_router
from .ontology_publication import create_ontology_publication_router
from .ontology_reads import OntologySourceProvider, create_ontology_reads_router
from .ontology_review import create_ontology_review_router


def create_ontology_router(
    *,
    legacy_publication: bool = True,
    source: OntologySourceProvider | None = None,
    authorize: ProjectAuthorizer | None = None,
) -> APIRouter:
    router = APIRouter()
    router.include_router(
        create_ontology_branches_router(
            legacy_publication=legacy_publication, authorize=authorize
        )
    )
    router.include_router(
        create_ontology_reads_router(source),
        dependencies=[
            Depends(project_permission_dependency(Permission.CORPUS_READ, authorize))
        ],
    )
    router.include_router(create_ontology_review_router(authorize=authorize))
    router.include_router(create_ontology_merge_router(authorize=authorize))
    router.include_router(
        create_ontology_publication_router(
            legacy_publication=legacy_publication, authorize=authorize
        )
    )
    return router
