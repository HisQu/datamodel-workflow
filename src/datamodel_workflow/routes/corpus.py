"""Authenticated source revision transport; scope comes only from installation config."""

from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pymongo.errors import PyMongoError

from ..auth import get_current_user
from ..corpus.config import CorpusPolicy
from ..corpus.import_config import CorpusImportConfig
from ..corpus.models import SourceConflict, SourceRevision, valid_id
from ..corpus.repository import history_cursor
from ..corpus.service import CorpusService
from ..corpus.visibility import CorpusUnavailable
from ..text_references import DocumentRef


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


class SourceView(BaseModel):
    revision: SourceRevision
    current: DocumentRef
    original: DocumentRef
    can_edit: bool
    activated: bool


@contextmanager
def source_errors() -> Iterator[None]:
    try:
        yield
    except SourceConflict as error:
        raise HTTPException(409, detail=jsonable_encoder({
            "message": str(error), "current": error.current, "candidate": error.candidate,
        })) from error
    except LookupError as error:
        raise HTTPException(404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error
    except CorpusUnavailable as error:
        raise HTTPException(503, detail=str(error)) from error
    except (PyMongoError, TimeoutError) as error:
        raise HTTPException(503, detail="Source temporarily unavailable; retry the same operation") from error


def create_corpus_router(
    *, service_factory: Callable[[], Awaitable[CorpusService]], policy: CorpusPolicy,
    imports: CorpusImportConfig | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/corpus", tags=["source revisions"])

    def reader(user: Annotated[dict[str, Any], Depends(get_current_user)]) -> dict[str, Any]:
        if not user.get("_id"):
            raise HTTPException(401, "Authentication required")
        if not policy.allows_read(str(user["_id"])):
            raise HTTPException(403, "Corpus read access denied")
        return user

    def can_edit(user: dict[str, Any]) -> bool:
        return (int(user.get("permission_level") or 0) >= 1
                and policy.allows_edit(str(user["_id"])))

    def editor(user: Annotated[dict[str, Any], Depends(reader)]) -> dict[str, Any]:
        if not can_edit(user):
            raise HTTPException(403, "Corpus edit access denied")
        return user

    Reader = Annotated[dict[str, Any], Depends(reader)]
    Editor = Annotated[dict[str, Any], Depends(editor)]
    DocumentId = Annotated[str, Query(min_length=1, max_length=200)]

    async def view(
        service: CorpusService, revision: SourceRevision, user: dict[str, Any],
    ) -> SourceView:
        identifier = revision.document.document_id
        current = await service.current(identifier)
        original = await service.repository.original(service.scope, identifier)
        if original is None:
            raise LookupError("original source not found")
        activated = await service.repository.is_activated(
            service.scope, identifier, revision.document.revision,
        )
        editable = can_edit(user)
        if not activated and not editable:
            raise HTTPException(404, "source revision not found")
        return SourceView(revision=revision, current=current.document,
                          original=original, can_edit=editable, activated=activated)

    @router.get("/source")
    async def read_source(
        document_id: DocumentId, user: Reader,
        revision: str | None = Query(default=None, max_length=200),
    ) -> SourceView:
        with source_errors():
            service = await service_factory()
            current = await service.current(document_id)
            selected = (await service.repository.read_revision(service.scope, document_id, revision)
                        if revision is not None else current)
            if selected is None:
                raise LookupError("source revision not found")
            return await view(service, selected, user)

    @router.get("/history")
    async def history(
        document_id: DocumentId, user: Reader,
        limit: int = Query(default=50, ge=1, le=100),
        before: str | None = Query(default=None, max_length=512),
    ) -> dict[str, Any]:
        _ = user
        with source_errors():
            service = await service_factory()
            await service.current(document_id)
            items = await service.repository.history(service.scope, document_id, limit=limit, before=before)
            return {"items": jsonable_encoder(items),
                    "next_before": history_cursor(items[-1]) if len(items) == limit else None}

    @router.post("/preview")
    async def preview(body: SourceEdit, user: Editor) -> dict[str, Any]:
        _ = user
        with source_errors():
            service = await service_factory()
            current, diff = await service.preview(body.document_id, body.expected_revision, body.sections)
            return {"diff": diff, "current": current.document.model_dump() if current else None}

    @router.post("/revisions", status_code=201)
    async def save(body: SourceSave, user: Editor) -> SourceView:
        with source_errors():
            service = await service_factory()
            saved = await service.save(
                body.document_id, sections=body.sections, expected_revision=body.expected_revision,
                operation_id=body.operation_id, author_id=str(user["_id"]), reason=body.reason,
            )
            return await view(service, saved, user)

    from .corpus_imports import create_import_router
    router.include_router(create_import_router(
        service_factory=service_factory, config=imports or CorpusImportConfig(),
        reader=reader, editor=editor, can_edit=can_edit,
    ))
    return router
