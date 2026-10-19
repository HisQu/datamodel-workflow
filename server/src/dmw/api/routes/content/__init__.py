"""HTTP routes of project content (module B): corpora and references to exact versions."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.content.corpora import corpora_router
from dmw.api.routes.content.references import references_router

CONTENT_ROUTERS: Final = (corpora_router, references_router)

__all__ = ["CONTENT_ROUTERS"]
