"""HTTP routes of project content (module B): corpora, references to exact versions, the
project's content and its change sets."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.content.change_sets import change_sets_router
from dmw.api.routes.content.content_reads import content_reads_router
from dmw.api.routes.content.corpora import corpora_router
from dmw.api.routes.content.project_content import project_content_router
from dmw.api.routes.content.references import references_router

CONTENT_ROUTERS: Final = (
    corpora_router,
    references_router,
    project_content_router,
    change_sets_router,
    content_reads_router,
)

__all__ = ["CONTENT_ROUTERS"]
