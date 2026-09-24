"""Bounded transport for one shared source-import review and activation flow."""

import hashlib
import json
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from pathlib import PureWindowsPath
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.types import Message

from ..corpus.import_config import CorpusImportConfig, MongoConnection
from ..corpus.import_inputs import ImportRecipe, ParsedImport, parse_import_bytes
from ..corpus.import_runtime import read_installed_mongo
from ..corpus.import_service import ImportService, ImportUnavailable
from ..corpus.models import valid_id
from ..corpus.mongo_source import MongoReadError, MongoReadResult
from ..corpus.service import CorpusService


class MongoImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    connection_id: str = Field(min_length=1, max_length=120)
    operation_id: str = Field(min_length=1, max_length=200)
    after_id: str | None = Field(default=None, min_length=1, max_length=200)


class ImportActivation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_preview_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


@contextmanager
def import_errors() -> Iterator[None]:
    # Reuse the source-revision conflict and validation contract.
    from .corpus import source_errors
    with source_errors():
        try:
            yield
        except MongoReadError as error:
            status = 422 if error.kind in {"limit", "invalid_source"} else 503
            raise HTTPException(status, str(error)) from error
        except ImportUnavailable as error:
            raise HTTPException(503, str(error)) from error
        except (PyMongoError, TimeoutError) as error:
            raise HTTPException(503, "Import temporarily unavailable; retry the same operation") from error


def create_import_router(
    *, service_factory: Callable[[], Awaitable[CorpusService]],
    config: CorpusImportConfig, reader: Callable[..., Any], editor: Callable[..., Any],
    can_edit: Callable[[dict[str, Any]], bool],
    mongo_reader: Callable[[MongoConnection, str | None], Awaitable[MongoReadResult]] = read_installed_mongo,
) -> APIRouter:
    router = APIRouter()
    Reader = Annotated[dict[str, Any], Depends(reader)]

    def importer(user: Annotated[dict[str, Any], Depends(editor)]) -> dict[str, Any]:
        if not config.enabled:
            raise HTTPException(403, "Source imports are disabled")
        return user

    Importer = Annotated[dict[str, Any], Depends(importer)]

    async def services() -> tuple[CorpusService, ImportService]:
        corpus = await service_factory()
        return corpus, ImportService(corpus.repository)

    @router.get("/records")
    async def records(user: Reader, after: str | None = Query(default=None, max_length=512),
                      limit: int = Query(default=50, ge=1, le=100)) -> dict[str, Any]:
        with import_errors():
            corpus = await service_factory()
            rows, cursor = await corpus.repository.list_current(corpus.scope, after=after, limit=limit)
            return {"items": [{"document_id": row.document.document_id,
                               "current": row.document.model_dump(),
                               "preview": "\n".join(row.sections)[:180]} for row in rows],
                    "next_after": cursor}

    @router.get("/import-capabilities")
    async def capabilities(user: Reader) -> dict[str, Any]:
        allowed = config.enabled and can_edit(user)
        return {"can_import": allowed, "formats": ["csv", "json", "text"],
                "max_bytes": config.limits.max_bytes, "max_records": config.limits.max_records,
                "connections": [{"id": item.source_id, "label": item.label,
                                 "max_records": item.limits.max_records,
                                 "recipe": item.recipe.model_dump(mode="json")}
                                for item in config.connections] if allowed else []}

    @router.post("/imports/upload", status_code=201)
    async def upload(request: Request, user: Importer) -> dict[str, Any]:
        received = 0

        async def bounded_receive() -> Message:
            nonlocal received
            message = await request.receive()
            received += len(message.get("body", b""))
            if received > config.limits.max_bytes + 64 * 1024:
                raise HTTPException(413, "Upload exceeds the installed byte limit")
            return message

        bounded = Request(request.scope, receive=bounded_receive)
        with import_errors():
            async with bounded.form(max_files=1, max_fields=3, max_part_size=16 * 1024) as form:
                if (set(form) - {"file", "recipe", "operation_id", "rights"}
                        or len(form.multi_items()) != len(form)):
                    raise ValueError("upload contains duplicate or unknown fields")
                file = form.get("file")
                if not isinstance(file, UploadFile):
                    raise ValueError("upload requires one file")
                recipe = ImportRecipe.model_validate_json(str(form.get("recipe", "")))
                operation = valid_id(form.get("operation_id"), "operation ID")  # type: ignore[arg-type]
                rights = json.loads(str(form.get("rights", "{}")))
                if not isinstance(rights, dict):
                    raise ValueError("rights metadata must be an object")
                filename = valid_id(PureWindowsPath(file.filename or "").name, "filename")
                raw = await file.read(config.limits.max_bytes + 1)
                if len(raw) > config.limits.max_bytes:
                    raise HTTPException(413, "Upload exceeds the installed byte limit")
                parsed = await run_in_threadpool(parse_import_bytes, raw, recipe, config.limits)
            corpus, imports = await services()
            # Resolve existing adapter-backed IDs before deciding whether an
            # import adds a record. The same facade protects manual corrections.
            await corpus.read_current_many(tuple(row.document_id for row in parsed.records))
            return await imports.stage(
                scope=corpus.scope, owner_id=str(user["_id"]), operation_id=operation,
                source={"kind": "upload", "connection_id": f"upload:{user['_id']}", "locator": filename},
                raw=raw, recipe=recipe, parsed=parsed, rights=rights,
            )

    @router.post("/imports/mongo", status_code=201)
    async def mongo(body: MongoImportRequest, user: Importer) -> dict[str, Any]:
        with import_errors():
            connection = next((item for item in config.connections if item.source_id == body.connection_id), None)
            if connection is None:
                raise HTTPException(404, "Source connection is not installed")
            corpus, imports = await services()
            source = {"kind": "installed_mongo", "connection_id": connection.source_id,
                      "locator": f"{connection.database}.{connection.collection}"}
            request_hash = hashlib.sha256(json.dumps(
                {"selection": connection.model_dump(mode="json", exclude={"uri_env", "label"}),
                 "after_id": body.after_id}, sort_keys=True, separators=(",", ":"),
            ).encode()).hexdigest()
            owner = str(user["_id"])
            previous = await imports.resume(corpus.scope, owner, body.operation_id, request_hash)
            if previous is not None:
                return previous
            page = await mongo_reader(connection, body.after_id)
            if not page.parsed:
                raise ValueError("No source records in this page")
            await corpus.read_current_many(tuple(row.document_id for row in page.parsed))
            return await imports.stage(
                scope=corpus.scope, owner_id=owner, operation_id=body.operation_id,
                source=source, raw=page.raw, recipe=connection.recipe,
                parsed=ParsedImport(hashlib.sha256(page.raw).hexdigest(), page.parsed),
                request_sha256=request_hash,
            )

    @router.get("/imports")
    async def recent(user: Importer) -> dict[str, Any]:
        with import_errors():
            corpus, imports = await services()
            return {"items": await imports.list_for(corpus.scope, str(user["_id"]))}

    @router.get("/imports/{import_id}")
    async def review(import_id: str, user: Importer) -> dict[str, Any]:
        with import_errors():
            corpus, imports = await services()
            return await imports.preview(corpus.scope, str(user["_id"]), import_id)

    @router.get("/imports/{import_id}/record")
    async def record(import_id: str, user: Importer,
                     document_id: str = Query(min_length=1, max_length=200)) -> dict[str, Any]:
        with import_errors():
            corpus, imports = await services()
            return await imports.record(corpus.scope, str(user["_id"]), import_id, document_id)

    @router.post("/imports/{import_id}/activate")
    async def activate(import_id: str, body: ImportActivation, user: Importer) -> dict[str, Any]:
        with import_errors():
            corpus, imports = await services()
            return await imports.activate(corpus.scope, str(user["_id"]), import_id, body.expected_preview_sha256)

    return router
