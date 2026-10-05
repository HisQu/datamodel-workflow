"""Freeze authorized run-local and recipe material sources once per preparation."""

from collections.abc import Mapping
import asyncio

from pydantic import JsonValue

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.pipeline.context import (
    ContextRequest,
    resolve_material_references,
)
from datamodel_workflow.pipeline.context_data import sources_context
from datamodel_workflow.steps.kinds.context import SourcesContext
from datamodel_workflow.runtime.settings.application import ApplicationSettings


class FrozenMaterialContext:
    def __init__(
        self,
        settings: ApplicationSettings,
        scope: ThreadScope,
        documents: tuple[SourceDocument, ...],
        selection: Mapping[str, DocumentRef] | None,
        frozen_sources: SourcesContext | None = None,
    ) -> None:
        self.settings, self.scope, self.documents = settings, scope, documents
        self.selection = dict(selection or {})
        self.frozen_sources = frozen_sources
        self.references: dict[str, DocumentRef] | None = None
        self.frozen: asyncio.Task[tuple[SourceDocument, ...]] | None = None

    async def _load(self, request: ContextRequest) -> tuple[SourceDocument, ...]:
        # load_thread_documents uses this same limit for selected run sources;
        # supporting selections share the primary sources' per-run envelope.
        references = resolve_material_references(
            request,
            self.scope,
            self.documents,
            self.selection,
            self.settings.workflow.max_batch_documents,
        )
        if self.frozen_sources is not None:
            available = {
                source.document
                for source in (*self.documents, *self.frozen_sources.materials)
            }
            if not set(references.values()).issubset(available):
                raise InvalidRequest(
                    "Materials conflict with recorded context",
                    code="pipeline.context_materials",
                )
            return self.frozen_sources.materials
        if self.references is not None and self.references != references:
            raise InvalidRequest(
                "Material selection changed during preparation",
                code="pipeline.material_context",
            )
        if self.frozen is None:
            from .inputs import load_reference_materials

            self.references = references
            self.frozen = asyncio.create_task(
                load_reference_materials(
                    references, self.documents, self.scope, self.settings
                )
            )
        return await self.frozen

    async def sources(self, request: ContextRequest) -> JsonValue:
        if self.frozen_sources is not None:
            await self._load(request)
            return self.frozen_sources.model_dump(mode="json")
        return sources_context(request.documents, await self._load(request)).model_dump(
            mode="json"
        )

    async def materials(self, request: ContextRequest) -> JsonValue:
        return {
            "documents": [
                source.model_dump(mode="json") for source in await self._load(request)
            ]
        }
