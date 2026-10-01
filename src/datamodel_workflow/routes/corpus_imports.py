"""Bounded transport for one shared source-import review and activation flow."""

import json
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from pathlib import PureWindowsPath
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from ..corpus.imports.config import CorpusImportConfig
from ..corpus.imports.commands import (
    AbsenceDecisionCommand,
    ImportCapture,
    ImportPageIdentity,
    ImportPayload,
)
from ..corpus.imports.capture import capture_installed_mongo_page
from ..corpus.imports.inputs import ImportRecipe, parse_import_bytes
from ..runtime.corpus_imports import read_installed_mongo
from ..runtime.corpus.imports.scan import ScanService
from ..runtime.corpus.imports.service import ImportService
from ..corpus.models import valid_id
from ..corpus.imports.readers import MongoReadError, MongoReader
from ..corpus.revision_encoding import MAX_LISTING_CURSOR
from ..corpus.service import CorpusService
from ..runtime.corpus.repository import CorpusRepository
from datamodel_workflow.core.errors import InvalidRequest
from .import_responses import (
    AbsenceDecisionResult,
    CorpusRecordPage,
    ImportCapabilities,
    ImportPage,
    ImportPreview,
    ImportRecord,
    ImportRowPage,
    ScanPage,
    ScanView,
)
from .error_contracts import request_data_errors
from .request_body import bounded_request
from .provenance import create_import_provenance_router


class MongoImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    connection_id: str = Field(min_length=1, max_length=120)
    operation_id: str = Field(min_length=1, max_length=200)
    after_id: str | None = Field(default=None, min_length=1, max_length=200)


class ImportActivation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_preview_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class AbsenceDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operation_id: str = Field(min_length=1, max_length=200)
    document_id: str = Field(min_length=1, max_length=200)
    action: Literal["keep", "exclude"]
    reason: str = Field(min_length=1, max_length=2000)
    expected_preview_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class GenerationSeal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operation_id: str = Field(min_length=1, max_length=200)
    page_import_ids: list[str] = Field(min_length=1)


class ScanStart(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    operation_id: str = Field(min_length=1, max_length=200)
    connection_id: str = Field(min_length=1, max_length=120)


@contextmanager
def import_errors() -> Iterator[None]:
    # Reuse the source-revision conflict and validation contract.
    from .corpus import source_errors

    with source_errors():
        try:
            yield
        except MongoReadError as error:
            if error.kind in {"limit", "invalid_source"}:
                raise InvalidRequest(
                    "The installed source selection exceeds its limits or is invalid.",
                    code="corpus.import.source_invalid",
                ) from None
            raise HTTPException(
                503,
                detail={
                    "code": "import_source_unavailable",
                    "message": "The installed source is unavailable; retry the same operation.",
                },
            ) from None


def import_capabilities(config: CorpusImportConfig, may_edit: bool) -> dict[str, Any]:
    allowed = config.enabled and may_edit
    return {
        "can_import": allowed,
        "can_scan": allowed and bool(config.connections),
        "formats": ["csv", "json", "text"],
        "max_bytes": config.limits.max_bytes,
        "max_records": config.limits.max_records,
        "connections": [
            {
                "id": item.source_id,
                "label": item.label,
                "max_records": item.limits.max_records,
                "recipe": item.recipe.model_dump(mode="json"),
            }
            for item in config.connections
        ]
        if allowed
        else [],
    }


def create_import_router(
    *,
    service_factory: Callable[[], Awaitable[CorpusService[CorpusRepository]]],
    config: CorpusImportConfig,
    reader: Callable[..., Any],
    editor: Callable[..., Any],
    can_edit: Callable[[dict[str, Any]], bool],
    mongo_reader: MongoReader = read_installed_mongo,
) -> APIRouter:
    router = APIRouter()
    Reader = Annotated[dict[str, Any], Depends(reader)]

    def importer(user: Annotated[dict[str, Any], Depends(editor)]) -> dict[str, Any]:
        if not config.enabled:
            raise HTTPException(403, "Source imports are disabled")
        return user

    Importer = Annotated[dict[str, Any], Depends(importer)]

    async def services() -> tuple[CorpusService[CorpusRepository], ImportService]:
        corpus = await service_factory()
        return corpus, ImportService(corpus.repository, config.limits)

    async def scan_services() -> tuple[CorpusService[CorpusRepository], ScanService]:
        corpus, imports = await services()
        return corpus, ScanService(
            imports, connections=config.connections, reader=mongo_reader
        )

    @router.get(
        "/records", response_model=CorpusRecordPage, response_model_exclude_unset=True
    )
    async def records(
        user: Reader,
        after: str | None = Query(default=None, max_length=MAX_LISTING_CURSOR),
        limit: int = Query(default=50, ge=1, le=100),
        q: str = Query(default="", max_length=120),
    ) -> CorpusRecordPage:
        with import_errors():
            corpus = await service_factory()
            rows, cursor = await corpus.repository.list_current(
                corpus.scope,
                after=after,
                limit=limit,
                query_prefix=q,
            )
            return CorpusRecordPage.model_validate(
                {
                    "items": [
                        {
                            "document_id": row.document.document_id,
                            "current": row.document.model_dump(),
                            "preview": "\n".join(row.sections)[:180],
                        }
                        for row in rows
                    ],
                    "next_after": cursor,
                }
            )

    @router.get(
        "/import-capabilities",
        response_model=ImportCapabilities,
        response_model_exclude_unset=True,
    )
    async def capabilities(user: Reader) -> ImportCapabilities:
        return ImportCapabilities.model_validate(
            import_capabilities(config, can_edit(user))
        )

    @router.post(
        "/imports/upload",
        status_code=201,
        response_model=ImportPreview,
        response_model_exclude_unset=True,
    )
    async def upload(request: Request, user: Importer) -> ImportPreview:
        bounded = bounded_request(
            request,
            max_bytes=config.limits.max_bytes + 64 * 1024,
            detail="Upload exceeds the installed byte limit",
        )
        with import_errors():
            async with bounded.form(
                max_files=1, max_fields=3, max_part_size=16 * 1024
            ) as form:
                if set(form) - {"file", "recipe", "operation_id", "rights"} or len(
                    form.multi_items()
                ) != len(form):
                    raise InvalidRequest(
                        "upload contains duplicate or unknown fields",
                        code="corpus.import.upload.fields_invalid",
                    )
                file = form.get("file")
                if not isinstance(file, UploadFile):
                    raise InvalidRequest(
                        "upload requires one file",
                        code="corpus.import.upload.file_required",
                    )
                with request_data_errors(
                    "Check the upload recipe.",
                    code="corpus.import.upload.recipe_invalid",
                ):
                    recipe = ImportRecipe.model_validate_json(
                        str(form.get("recipe", ""))
                    )
                with request_data_errors(
                    "Check the operation ID.",
                    code="corpus.import.upload.operation_id_invalid",
                ):
                    operation = valid_id(form.get("operation_id"), "operation ID")  # type: ignore[arg-type]
                with request_data_errors(
                    "Check the rights metadata JSON.",
                    code="corpus.import.upload.rights_syntax",
                ):
                    rights = json.loads(str(form.get("rights", "{}")))
                if not isinstance(rights, dict):
                    raise InvalidRequest(
                        "rights metadata must be an object",
                        code="corpus.import.upload.rights_type",
                    )
                with request_data_errors(
                    "Select a file with a valid filename.",
                    code="corpus.import.upload.filename_invalid",
                ):
                    filename = valid_id(
                        PureWindowsPath(file.filename or "").name, "filename"
                    )
                raw = await file.read(config.limits.max_bytes + 1)
                if len(raw) > config.limits.max_bytes:
                    raise HTTPException(413, "Upload exceeds the installed byte limit")
                parsed = await run_in_threadpool(
                    parse_import_bytes, raw, recipe, config.limits
                )
            corpus, imports = await services()
            # Resolve existing adapter-backed IDs before deciding whether an
            # import adds a record. The same facade protects manual corrections.
            await corpus.read_current_many(
                tuple(row.document_id for row in parsed.records)
            )
            page = await imports.stage(
                scope=corpus.scope,
                owner_id=str(user["_id"]),
                page=ImportPageIdentity(operation_id=operation),
                capture=ImportCapture(
                    source={
                        "kind": "upload",
                        "connection_id": f"upload:{user['_id']}",
                        "locator": filename,
                    },
                    rights=rights,
                ),
                payload=ImportPayload(raw=raw, recipe=recipe, parsed=parsed),
            )
            return ImportPreview.model_validate(
                await imports.assemble_generation(
                    corpus.scope,
                    str(user["_id"]),
                    operation_id=f"{operation}-generation",
                    page_import_ids=(page["import_id"],),
                )
            )

    @router.post(
        "/imports/mongo",
        status_code=201,
        response_model=ImportPreview,
        response_model_exclude_unset=True,
    )
    async def mongo(body: MongoImportRequest, user: Importer) -> ImportPreview:
        with import_errors():
            connection = next(
                (
                    item
                    for item in config.connections
                    if item.source_id == body.connection_id
                ),
                None,
            )
            if connection is None:
                raise HTTPException(404, "Source connection is not installed")
            corpus, imports = await services()
            page = await capture_installed_mongo_page(
                corpus,
                imports,
                connection,
                owner_id=str(user["_id"]),
                operation_id=body.operation_id,
                after_id=body.after_id,
                reader=mongo_reader,
            )
            if page is None:
                raise InvalidRequest(
                    "No source records in this page", code="corpus.import.page_empty"
                )
            return ImportPreview.model_validate(page)

    @router.post(
        "/imports/generations",
        status_code=201,
        response_model=ImportPreview,
        response_model_exclude_unset=True,
    )
    async def seal_generation(body: GenerationSeal, user: Importer) -> ImportPreview:
        with import_errors():
            corpus, imports = await services()
            return ImportPreview.model_validate(
                await imports.assemble_generation(
                    corpus.scope,
                    str(user["_id"]),
                    operation_id=body.operation_id,
                    page_import_ids=tuple(body.page_import_ids),
                )
            )

    @router.post(
        "/imports/scans",
        status_code=202,
        response_model=ScanView,
        response_model_exclude_unset=True,
    )
    async def start_scan(body: ScanStart, user: Importer) -> ScanView:
        with import_errors():
            corpus, scans = await scan_services()
            return ScanView.model_validate(
                await scans.start(
                    corpus.scope,
                    str(user["_id"]),
                    body.operation_id,
                    body.connection_id,
                )
            )

    @router.get(
        "/imports/scans", response_model=ScanPage, response_model_exclude_unset=True
    )
    async def list_scans(
        user: Importer,
        after: str | None = Query(default=None, min_length=1, max_length=200),
        limit: int = Query(default=50, ge=1, le=50),
    ) -> ScanPage:
        with import_errors():
            corpus, scans = await scan_services()
            return ScanPage.model_validate(
                await scans.list_for(
                    corpus.scope, str(user["_id"]), after=after, limit=limit
                )
            )

    @router.get(
        "/imports/scans/{scan_id}",
        response_model=ScanView,
        response_model_exclude_unset=True,
    )
    async def scan_status(scan_id: str, user: Importer) -> ScanView:
        with import_errors():
            corpus, scans = await scan_services()
            return ScanView.model_validate(
                await scans.status(corpus.scope, str(user["_id"]), scan_id)
            )

    @router.post(
        "/imports/scans/{scan_id}/resume",
        status_code=202,
        response_model=ScanView,
        response_model_exclude_unset=True,
    )
    async def resume_scan(scan_id: str, user: Importer) -> ScanView:
        with import_errors():
            corpus, scans = await scan_services()
            return ScanView.model_validate(
                await scans.resume(corpus.scope, str(user["_id"]), scan_id)
            )

    @router.post(
        "/imports/scans/{scan_id}/stop",
        response_model=ScanView,
        response_model_exclude_unset=True,
    )
    async def stop_scan(scan_id: str, user: Importer) -> ScanView:
        with import_errors():
            corpus, scans = await scan_services()
            return ScanView.model_validate(
                await scans.stop(corpus.scope, str(user["_id"]), scan_id)
            )

    @router.post(
        "/imports/scans/{scan_id}/seal",
        status_code=201,
        response_model=ImportPreview,
        response_model_exclude_unset=True,
    )
    async def seal_scan(scan_id: str, user: Importer) -> ImportPreview:
        with import_errors():
            corpus, scans = await scan_services()
            return ImportPreview.model_validate(
                await scans.seal(corpus.scope, str(user["_id"]), scan_id)
            )

    @router.get(
        "/imports", response_model=ImportPage, response_model_exclude_unset=True
    )
    async def recent(user: Importer) -> ImportPage:
        with import_errors():
            corpus, imports = await services()
            return ImportPage.model_validate(
                {"items": await imports.list_for(corpus.scope, str(user["_id"]))}
            )

    @router.get(
        "/imports/{import_id}",
        response_model=ImportPreview,
        response_model_exclude_unset=True,
    )
    async def review(import_id: str, user: Importer) -> ImportPreview:
        with import_errors():
            corpus, imports = await services()
            return ImportPreview.model_validate(
                await imports.preview(corpus.scope, str(user["_id"]), import_id)
            )

    @router.get(
        "/imports/{import_id}/rows",
        response_model=ImportRowPage,
        response_model_exclude_unset=True,
    )
    async def review_rows(
        import_id: str,
        user: Importer,
        expected_preview_sha256: str = Query(pattern=r"^[0-9a-f]{64}$"),
        after_id: str | None = Query(default=None, min_length=1, max_length=200),
        limit: int = Query(default=100, ge=1, le=100),
    ) -> ImportRowPage:
        with import_errors():
            corpus, imports = await services()
            return ImportRowPage.model_validate(
                await imports.rows(
                    corpus.scope,
                    str(user["_id"]),
                    import_id,
                    expected_preview_sha256=expected_preview_sha256,
                    after_id=after_id,
                    limit=limit,
                )
            )

    @router.get(
        "/imports/{import_id}/record",
        response_model=ImportRecord,
        response_model_exclude_unset=True,
    )
    async def record(
        import_id: str,
        user: Importer,
        document_id: str = Query(min_length=1, max_length=200),
    ) -> ImportRecord:
        with import_errors():
            corpus, imports = await services()
            return ImportRecord.model_validate(
                await imports.record(
                    corpus.scope, str(user["_id"]), import_id, document_id
                )
            )

    @router.post(
        "/imports/{import_id}/absence-decisions",
        response_model=AbsenceDecisionResult,
        response_model_exclude_unset=True,
    )
    async def decide_absence(
        import_id: str, body: AbsenceDecision, user: Importer
    ) -> AbsenceDecisionResult:
        with import_errors():
            corpus, imports = await services()
            return AbsenceDecisionResult.model_validate(
                await imports.decide_absence(
                    corpus.scope,
                    str(user["_id"]),
                    import_id,
                    AbsenceDecisionCommand(
                        operation_id=body.operation_id,
                        document_id=body.document_id,
                        action=body.action,
                        reason=body.reason,
                        expected_preview_sha256=body.expected_preview_sha256,
                    ),
                )
            )

    @router.post(
        "/imports/{import_id}/activate",
        response_model=ImportPreview,
        response_model_exclude_unset=True,
    )
    async def activate(
        import_id: str, body: ImportActivation, user: Importer
    ) -> ImportPreview:
        with import_errors():
            corpus, imports = await services()
            return ImportPreview.model_validate(
                await imports.activate(
                    corpus.scope,
                    str(user["_id"]),
                    import_id,
                    body.expected_preview_sha256,
                )
            )

    router.include_router(
        create_import_provenance_router(services=services, importer=importer)
    )
    return router
