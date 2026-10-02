"""Compose the retained historical ontology API from its semantic owners."""

from fastapi import APIRouter
from ..runtime.ontology_source import OntologyReadSource

from .ontology_branches import create_ontology_branches_router
from .ontology_merge import create_ontology_merge_router
from .ontology_publication import create_ontology_publication_router
from .ontology_reads import create_ontology_reads_router
from .ontology_review import create_ontology_review_router


def create_ontology_router(
    *, legacy_publication: bool = True, source: OntologyReadSource | None = None
) -> APIRouter:
    router = APIRouter()
    router.include_router(
        create_ontology_branches_router(legacy_publication=legacy_publication)
    )
    router.include_router(create_ontology_reads_router(source))
    router.include_router(create_ontology_review_router())
    router.include_router(create_ontology_merge_router())
    router.include_router(
        create_ontology_publication_router(legacy_publication=legacy_publication)
    )
    return router
