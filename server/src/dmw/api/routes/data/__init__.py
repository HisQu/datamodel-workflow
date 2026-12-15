"""Routes of knowledge data (module D): extraction results and their curation, datasets,
their versions, packages and exports, and reading rounds (knowledge-data.md, Provided
interface). The IRI resolver is built from the configured base (`identifiers_router`)."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.data.datasets import datasets_router
from dmw.api.routes.data.extractions import extractions_router
from dmw.api.routes.data.identifiers import identifiers_router
from dmw.api.routes.data.reading_rounds import reading_rounds_router
from dmw.api.routes.data.regest import regest_router
from dmw.api.routes.data.releases import releases_router
from dmw.api.routes.data.round_reruns import round_reruns_router

DATA_ROUTERS: Final = (
    extractions_router,
    datasets_router,
    releases_router,
    regest_router,
    reading_rounds_router,
    round_reruns_router,
)

__all__ = ["DATA_ROUTERS", "identifiers_router"]
