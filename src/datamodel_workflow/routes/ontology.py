"""Compose the retained historical ontology API from its semantic owners."""

from fastapi import APIRouter

from ..application_settings import ApplicationSettings
from .ontology_branches import create_ontology_branches_router
from .ontology_merge import create_ontology_merge_router
from .ontology_publication import create_ontology_publication_router
from .ontology_reads import create_ontology_reads_router
from .ontology_review import create_ontology_review_router


def create_ontology_router(*, settings: ApplicationSettings | None = None) -> APIRouter:
    # Resolve pure defaults once; the application supplies its loaded settings.
    resolved = settings if settings is not None else ApplicationSettings()
    router = APIRouter()
    router.include_router(create_ontology_branches_router(resolved))
    router.include_router(create_ontology_reads_router(resolved))
    router.include_router(create_ontology_review_router())
    router.include_router(create_ontology_merge_router())
    router.include_router(create_ontology_publication_router(resolved))
    return router
