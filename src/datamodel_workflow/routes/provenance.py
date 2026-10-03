"""Recorded pipeline and source provenance through their authoritative owners."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, Protocol
from fastapi import APIRouter, Depends, Query
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.threads.pipeline import CheckpointBody
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.runtime.corpus.imports.provenance import load_import_activation
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.models import SourceRevision
from datamodel_workflow.corpus.provenance import corpus_events_input
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.rdf.graphs import RdfInput, canonical_rdf_input
from .thread_responses import ProvenanceView
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error


def provenance_response(result: RdfInput) -> ProvenanceView:
    return ProvenanceView(
        format="nt", sha256=result.sha256, content=result.content.decode("utf-8")
    )


def create_thread_provenance_router(
    *,
    scope: Callable[..., Awaitable[ThreadScope]],
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
) -> APIRouter:
    router = APIRouter()

    async def project(
        thread_id: str, item_id: str, revision: int | None, owner: ThreadScope
    ) -> ProvenanceView:
        service = await service_factory()
        thread = await service.store.get(thread_id, owner)
        recorded = next(
            (
                item.body
                for item in thread.items
                if isinstance(item.body, CheckpointBody)
                and item.body.item_id == item_id
            ),
            None,
        )
        if recorded is None:
            raise ResourceNotFound("Recorded result does not exist")
        prepared = next(
            (
                item.body
                for item in thread.items
                if item.body.type == "prepared" and item.body.run_id == recorded.run_id
            ),
            None,
        )
        if prepared is None:
            raise ResourceNotFound("Recorded preparation does not exist")
        frozen = await service.store.prepared_for(
            thread.model_copy(update={"prepared": prepared})
        )
        checkpoints = await service.store.checkpoints(
            thread.model_copy(update={"prepared": prepared})
        )
        selected = checkpoints[recorded.ordinal]
        if selected.result is None:
            raise ResourceNotFound("Recorded step has no result")
        if revision is not None and revision != selected.ordinal + 1:
            raise InvalidRequest(
                "Result revision changed", code="thread.result_revision"
            )
        await service.results.lookup(selected.result.reference, owner)
        graph = await asyncio.to_thread(
            build_provenance,
            frozen,
            checkpoints[: recorded.ordinal + 1],
            service.registry,
            bounded_executor=run_bounded,
        )
        return provenance_response(
            canonical_rdf_input("pipeline.nt", graph, format="nt")
        )

    @router.get(
        "/{thread_id}/drafts/{draft_item_id}/provenance", response_model=ProvenanceView
    )
    async def draft_provenance(
        thread_id: str,
        draft_item_id: str,
        revision: int = Query(ge=1),
        owner: ThreadScope = Depends(scope),
    ) -> ProvenanceView:
        with domain_errors(map_pipeline_error):
            return await project(thread_id, draft_item_id, revision, owner)

    @router.get(
        "/{thread_id}/cq-decisions/{item_id}/provenance", response_model=ProvenanceView
    )
    async def cq_provenance(
        thread_id: str, item_id: str, owner: ThreadScope = Depends(scope)
    ) -> ProvenanceView:
        with domain_errors(map_pipeline_error):
            return await project(thread_id, item_id, None, owner)

    return router


class SourceView(Protocol):
    revision: SourceRevision


def create_source_provenance_router(
    *,
    service_factory: Callable[[], Awaitable[CorpusService[CorpusRepository]]],
    reader: Callable[..., Any],
    view: Callable[
        [CorpusService[CorpusRepository], str, str | None, dict[str, Any]],
        Awaitable[SourceView],
    ],
) -> APIRouter:
    from datamodel_workflow.http_transport.errors import domain_errors, map_source_error

    router = APIRouter()

    @router.get("/source/provenance", response_model=ProvenanceView)
    async def source_provenance(
        document_id: str = Query(min_length=1, max_length=200),
        revision: str = Query(min_length=1, max_length=200),
        user: dict[str, Any] = Depends(reader),
    ) -> ProvenanceView:
        with domain_errors(map_source_error):
            service = await service_factory()
            document_id = service.lookup_document_id(document_id)
            await service.current(document_id)
            selected = await view(service, document_id, revision, user)
            return provenance_response(
                await asyncio.to_thread(corpus_events_input, selected.revision)
            )

    return router


def create_import_provenance_router(
    *,
    services: Callable[
        [], Awaitable[tuple[CorpusService[CorpusRepository], ImportService]]
    ],
    importer: Callable[..., Any],
) -> APIRouter:
    from datamodel_workflow.http_transport.errors import domain_errors, map_import_error

    router = APIRouter()

    @router.get("/imports/{import_id}/provenance", response_model=ProvenanceView)
    async def activation_provenance(
        import_id: str, user: dict[str, Any] = Depends(importer)
    ) -> ProvenanceView:
        with domain_errors(map_import_error):
            corpus, imports = await services()
            receipt = await load_import_activation(
                imports, corpus.scope, str(user["_id"]), import_id
            )
            return provenance_response(
                await asyncio.to_thread(corpus_events_input, receipt)
            )

    return router
