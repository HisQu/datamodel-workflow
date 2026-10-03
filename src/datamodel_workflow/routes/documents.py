"""Neutral source and accepted-result reads with exact revision identities."""

from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends, Path, Query

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.http_transport.errors import domain_errors, map_source_error
from datamodel_workflow.pipeline.document_results import DocumentResults, DocumentView
from datamodel_workflow.runtime.documents import Documents


def create_documents_router(
    *,
    service_factory: Callable[[], Awaitable[Documents]],
    scope: Callable[..., Awaitable[ThreadScope]],
) -> APIRouter:
    router = APIRouter(prefix="/api/corpus/documents", tags=["documents"])

    @router.get("", response_model=DocumentView)
    async def document(
        document_id: str = Query(min_length=1, max_length=200),
        corpus_id: str = Query(min_length=1, max_length=200),
        revision: str | None = Query(default=None, min_length=1, max_length=200),
        branch: str = Query(default="main", min_length=1, max_length=120),
        owner: ThreadScope = Depends(scope),
    ) -> DocumentView:
        with domain_errors(map_source_error):
            return await (await service_factory()).read(
                corpus_id, document_id, owner, revision=revision, branch=branch
            )

    @router.get("/{document_key}/results", response_model=DocumentResults)
    async def results(
        document_key: str = Path(min_length=1, max_length=2200),
        type: str | None = Query(
            default=None, pattern=r"^[a-z][a-z0-9_]*$", max_length=80
        ),
        revision: str | None = Query(default=None, min_length=1, max_length=200),
        branch: str = Query(default="main", min_length=1, max_length=120),
        after: str | None = Query(default=None, pattern=r"^[0-9a-f]{64}$"),
        limit: int = Query(default=50, ge=1, le=100),
        owner: ThreadScope = Depends(scope),
    ) -> DocumentResults:
        with domain_errors(map_source_error):
            return await (await service_factory()).list_results(
                document_key,
                owner,
                result_type=type,
                revision=revision,
                branch=branch,
                after=after,
                limit=limit,
            )

    return router
