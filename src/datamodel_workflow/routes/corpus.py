"""Authenticated source revision transport; scope comes only from installation config."""

from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any, Self

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..auth import get_current_user
from ..corpus.config import CorpusPolicy
from ..corpus.derivatives import (
    LINES_RECIPE,
)
from ..corpus.imports.config import CorpusImportConfig
from ..corpus.models import CorpusReadAccessDenied, SourceConflict, valid_id
from ..corpus.revision_encoding import history_cursor
from ..corpus.service import CorpusService
from ..runtime.corpus.repository import CorpusRepository
from ..corpus.models import CorpusUnavailable
from ..runtime.corpus.errors import corpus_storage_errors
from datamodel_workflow.core.errors import ResourceNotFound
from .corpus_responses import (
    DerivativePage,
    DerivativePreview,
    DerivativeSummaryView,
    DerivativeView,
    SourceHistory,
    SourcePreview,
    SourceView,
)
from .error_contracts import domain_errors
from .provenance import create_source_provenance_router


class SourceEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    document_id: str = Field(min_length=1, max_length=200)
    expected_revision: str | None = Field(max_length=200)
    sections: list[str] = Field(min_length=1, max_length=1000)
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def valid_reason(cls, value: str) -> str:
        return valid_id(value, "reason", maximum=2000)


class SourceSave(SourceEdit):
    operation_id: str = Field(min_length=1, max_length=200)


DocumentId = Annotated[str, Query(min_length=1, max_length=200)]


class DerivativeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    document_id: str = Field(min_length=1, max_length=200)
    expected_revision: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=200)
    recipe_kind: str = Field(min_length=1, max_length=200)
    recipe_version: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def supported_recipe(self) -> Self:
        if (self.recipe_kind, self.recipe_version) != (
            LINES_RECIPE.kind,
            LINES_RECIPE.version,
        ):
            raise ValueError("unsupported derivative recipe")
        return self

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        return valid_id(value, "derivative name")


class DerivativeSave(DerivativeRequest):
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def valid_reason(cls, value: str) -> str:
        return valid_id(value, "review reason", maximum=2000)


@contextmanager
def source_errors() -> Iterator[None]:
    with domain_errors():
        try:
            with corpus_storage_errors():
                yield
        except SourceConflict as error:
            raise HTTPException(
                409,
                detail=jsonable_encoder(
                    {
                        "code": "source_conflict",
                        "message": "The source changed; refresh and retry.",
                        "current": error.current,
                        "candidate": error.candidate,
                    }
                ),
            ) from None
        except (CorpusUnavailable, TimeoutError):
            raise HTTPException(
                503,
                detail={
                    "code": "source_unavailable",
                    "message": "Source temporarily unavailable; retry the same operation.",
                },
            ) from None


def create_corpus_router(
    *,
    service_factory: Callable[[], Awaitable[CorpusService[CorpusRepository]]],
    policy: CorpusPolicy,
    imports: CorpusImportConfig | None = None,
    policy_reader: Callable[[], CorpusPolicy] | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/corpus", tags=["source revisions"])

    def current_policy() -> CorpusPolicy:
        if policy_reader is None:
            return policy
        try:
            return policy_reader()
        except CorpusReadAccessDenied:
            raise HTTPException(
                403,
                detail={
                    "code": "corpus_read_denied",
                    "message": "Corpus read access denied.",
                },
            ) from None

    def reader(
        user: Annotated[dict[str, Any], Depends(get_current_user)],
    ) -> dict[str, Any]:
        if not user.get("_id"):
            raise HTTPException(401, "Authentication required")
        if not current_policy().allows_read(str(user["_id"])):
            raise HTTPException(403, "Corpus read access denied")
        return user

    def can_edit(user: dict[str, Any]) -> bool:
        return int(
            user.get("permission_level") or 0
        ) >= 1 and current_policy().allows_edit(str(user["_id"]))

    def editor(user: Annotated[dict[str, Any], Depends(reader)]) -> dict[str, Any]:
        if not can_edit(user):
            raise HTTPException(403, "Corpus edit access denied")
        return user

    Reader = Annotated[dict[str, Any], Depends(reader)]
    Editor = Annotated[dict[str, Any], Depends(editor)]

    async def view(
        service: CorpusService[CorpusRepository],
        document_id: str,
        revision: str | None,
        user: dict[str, Any],
    ) -> SourceView:
        selected, current, original, activated = await service.repository.source_view(
            service.scope,
            document_id,
            revision,
        )
        editable = can_edit(user)
        if not activated and not editable:
            raise HTTPException(404, "source revision not found")
        return SourceView(
            revision=selected,
            current=current.document,
            original=original,
            can_edit=editable,
            activated=activated,
        )

    @router.get("/source", response_model=SourceView)
    async def read_source(
        document_id: DocumentId,
        user: Reader,
        revision: str | None = Query(default=None, max_length=200),
    ) -> SourceView:
        with source_errors():
            service = await service_factory()
            document_id = service.lookup_document_id(document_id)
            await service.current(document_id)
            return await view(service, document_id, revision, user)

    @router.get(
        "/history", response_model=SourceHistory, response_model_exclude_unset=True
    )
    async def history(
        document_id: DocumentId,
        user: Reader,
        limit: int = Query(default=50, ge=1, le=100),
        before: str | None = Query(default=None, max_length=512),
    ) -> SourceHistory:
        _ = user
        with source_errors():
            service = await service_factory()
            document_id = service.lookup_document_id(document_id)
            await service.current(document_id)
            items = await service.repository.history(
                service.scope, document_id, limit=limit, before=before
            )
            return SourceHistory.model_validate(
                {
                    "items": jsonable_encoder(items),
                    "next_before": history_cursor(items[-1])
                    if len(items) == limit
                    else None,
                }
            )

    @router.post(
        "/preview", response_model=SourcePreview, response_model_exclude_unset=True
    )
    async def preview(body: SourceEdit, user: Editor) -> SourcePreview:
        _ = user
        with source_errors():
            service = await service_factory()
            document_id = service.lookup_document_id(body.document_id)
            current, diff = await service.preview(
                document_id, body.expected_revision, body.sections
            )
            return SourcePreview.model_validate(
                {
                    "diff": diff,
                    "current": current.document.model_dump() if current else None,
                }
            )

    @router.post("/revisions", status_code=201, response_model=SourceView)
    async def save(body: SourceSave, user: Editor) -> SourceView:
        with source_errors():
            service = await service_factory()
            document_id = service.lookup_document_id(body.document_id)
            saved = await service.save(
                document_id,
                sections=body.sections,
                expected_revision=body.expected_revision,
                operation_id=body.operation_id,
                author_id=str(user["_id"]),
                reason=body.reason,
            )
            return await view(service, document_id, saved.document.revision, user)

    @router.post(
        "/derivatives/preview",
        response_model=DerivativePreview,
        response_model_exclude_unset=True,
    )
    async def preview_derivative(
        body: DerivativeRequest, user: Editor
    ) -> DerivativePreview:
        _ = user
        with source_errors():
            service = await service_factory()
            document_id = service.lookup_document_id(body.document_id)
            proposal, current = await service.preview_derivative(
                document_id,
                body.expected_revision,
                body.name,
            )
            return DerivativePreview.model_validate(
                {
                    "proposal": jsonable_encoder(proposal),
                    "current": current.document.model_dump(),
                }
            )

    @router.post(
        "/derivatives",
        status_code=201,
        response_model=DerivativeView,
        response_model_exclude_unset=True,
    )
    async def save_derivative(body: DerivativeSave, user: Editor) -> DerivativeView:
        with source_errors():
            service = await service_factory()
            document_id = service.lookup_document_id(body.document_id)
            saved = await service.save_derivative(
                document_id,
                body.expected_revision,
                body.name,
                author_id=str(user["_id"]),
                reason=body.reason,
            )
            current = await service.current(document_id)
            return DerivativeView(
                derivative=saved, current_source=current.document == saved.source
            )

    @router.get(
        "/derivatives", response_model=DerivativePage, response_model_exclude_unset=True
    )
    async def list_derivatives(
        document_id: DocumentId,
        user: Reader,
        limit: int = Query(default=50, ge=1, le=100),
        before: str | None = Query(default=None, max_length=2048),
    ) -> DerivativePage:
        _ = user
        with source_errors():
            service = await service_factory()
            document_id = service.lookup_document_id(document_id)
            try:
                current = (await service.current(document_id)).document
            except ResourceNotFound:
                current = None
            items, next_before = await service.repository.derivatives.list(
                service.scope,
                document_id,
                limit=limit,
                before=before,
            )
            if current is None and not items and before is None:
                raise ResourceNotFound("source document not found")
            return DerivativePage.model_validate(
                {
                    "items": [
                        DerivativeSummaryView(
                            derivative=item,
                            current_source=current == item.source,
                        ).model_dump()
                        for item in items
                    ],
                    "next_before": next_before,
                }
            )

    @router.get(
        "/derivative", response_model=DerivativeView, response_model_exclude_unset=True
    )
    async def read_derivative(
        name: Annotated[str, Query(min_length=1, max_length=200)],
        revision: Annotated[str, Query(min_length=1, max_length=200)],
        document_id: DocumentId,
        user: Reader,
    ) -> DerivativeView:
        _ = user
        with source_errors():
            service = await service_factory()
            document_id = service.lookup_document_id(document_id)
            item = await service.repository.derivatives.read(
                service.scope,
                document_id,
                name,
                revision,
            )
            if item is None:
                raise ResourceNotFound("derivative not found")
            try:
                current = (await service.current(document_id)).document
            except ResourceNotFound:
                current = None
            return DerivativeView(
                derivative=item, current_source=current == item.source
            )

    from .corpus_imports import create_import_router

    router.include_router(
        create_import_router(
            service_factory=service_factory,
            config=imports or CorpusImportConfig(),
            reader=reader,
            editor=editor,
            can_edit=can_edit,
        )
    )
    router.include_router(
        create_source_provenance_router(
            service_factory=service_factory, reader=reader, view=view
        )
    )
    return router
