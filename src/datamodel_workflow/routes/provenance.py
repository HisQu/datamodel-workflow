"""Read-only provenance transport over existing authorized history owners."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from fastapi import APIRouter, Depends, Query

from ..runtime.corpus.imports.service import ImportService
from ..corpus.models import SourceRevision
from ..corpus.provenance import corpus_events_input
from ..runtime.corpus.imports.provenance import load_import_activation
from ..corpus.service import CorpusService
from ..runtime.corpus.repository import CorpusRepository
from ..rdf import RdfInput
from ..threads.cq.catalogue import CatalogueReader
from ..threads.event_provenance import (
    cq_decision_events_input,
    load_thread_draft_events,
    thread_draft_events_input,
)
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from ..threads.prepared import CheckFrozenSources
from ..threads.provenance import draft_provenance_input, load_draft_provenance
from ..threads.service import ThreadService
from .thread_contracts import thread_errors
from .thread_responses import ProvenanceView


def provenance_response(result: RdfInput) -> ProvenanceView:
    return ProvenanceView(
        format="nt", sha256=result.sha256, content=result.content.decode("utf-8")
    )


def create_thread_provenance_router(
    *,
    scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ThreadService]],
    check_branch: Callable[[str], Awaitable[None]],
    check_frozen_sources: CheckFrozenSources | None,
    catalogue_reader: CatalogueReader | None,
) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/{thread_id}/drafts/{draft_item_id}/provenance", response_model=ProvenanceView
    )
    async def draft_provenance(
        thread_id: str,
        draft_item_id: str,
        revision: int = Query(ge=1),
        owner: ThreadScope = Depends(scope),
    ) -> ProvenanceView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            if thread.task == "datamodel":
                history = await load_draft_provenance(
                    service.repository,
                    owner,
                    ModellingDraftRef(
                        model_thread_id=thread_id,
                        draft_item_id=draft_item_id,
                        draft_revision=revision,
                    ),
                )
                result = await asyncio.to_thread(draft_provenance_input, history)
            else:
                events = await load_thread_draft_events(
                    service.repository, owner, thread_id, draft_item_id, revision
                )
                result = await asyncio.to_thread(thread_draft_events_input, events)
            return provenance_response(result)

    @router.get(
        "/{thread_id}/cq-decisions/{item_id}/provenance", response_model=ProvenanceView
    )
    async def cq_provenance(
        thread_id: str,
        item_id: str,
        owner: ThreadScope = Depends(scope),
    ) -> ProvenanceView:
        with thread_errors():
            service = await service_factory()
            thread = await service.repository.get(thread_id, owner)
            await check_branch(thread.branch)
            return provenance_response(
                await cq_decision_events_input(
                    service,
                    thread,
                    owner,
                    item_id,
                    check_frozen_sources,
                    catalogue_reader,
                )
            )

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
    from .corpus import source_errors

    router = APIRouter()

    @router.get("/source/provenance", response_model=ProvenanceView)
    async def source_provenance(
        document_id: str = Query(min_length=1, max_length=200),
        revision: str = Query(min_length=1, max_length=200),
        user: dict[str, Any] = Depends(reader),
    ) -> ProvenanceView:
        with source_errors():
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
    from .corpus_imports import import_errors

    router = APIRouter()

    @router.get("/imports/{import_id}/provenance", response_model=ProvenanceView)
    async def activation_provenance(
        import_id: str, user: dict[str, Any] = Depends(importer)
    ) -> ProvenanceView:
        with import_errors():
            corpus, imports = await services()
            receipt = await load_import_activation(
                imports, corpus.scope, str(user["_id"]), import_id
            )
            return provenance_response(
                await asyncio.to_thread(corpus_events_input, receipt)
            )

    return router
