"""Thin authenticated export/download transport over accepted authority."""

import asyncio
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response

from ..export.models import ExportCommand, ExportProgress
from ..export.errors import ExportWriteDenied
from ..export.serialization import export_archive
from ..export.service import ExportService
from ..extraction.release import AcceptedExtractionRef, ReleaseModel
from datamodel_workflow.core.text_references import ReferenceId
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.http_errors import domain_errors


class StartExport(ReleaseModel):
    operation_id: ReferenceId
    selection: AcceptedExtractionRef
    destination_id: ReferenceId
    mode: Literal["immutable_graphs", "live_promotion"] = "immutable_graphs"


@contextmanager
def export_errors() -> Iterator[None]:
    with domain_errors():
        try:
            yield
        except ExportWriteDenied:
            raise HTTPException(
                403,
                detail={
                    "code": "export_write_denied",
                    "message": "Export destination write access denied.",
                },
            ) from None


def create_extraction_export_router(
    *,
    scope: Callable[..., ThreadScope],
    service_factory: Callable[[], Awaitable[ExportService]],
    check_branch: Callable[[str], Awaitable[None]],
) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/download",
        response_class=Response,
        response_model=None,
        responses={
            200: {
                "content": {
                    "application/zip": {
                        "schema": {"type": "string", "format": "binary"}
                    }
                }
            }
        },
    )
    async def download(
        reference: AcceptedExtractionRef, owner: ThreadScope = Depends(scope)
    ) -> Response:
        with export_errors():
            await check_branch(reference.branch)
            service = await service_factory()
            package = await service.download(owner, reference)
            content = await asyncio.to_thread(export_archive, package)
            return Response(
                content,
                media_type="application/zip",
                headers={
                    "Content-Disposition": 'attachment; filename="accepted-extraction.zip"',
                    "ETag": '"' + package.manifest_sha256 + '"',
                    "Cache-Control": "private, no-store",
                },
            )

    @router.post("", response_model=ExportProgress)
    async def start(
        body: StartExport, owner: ThreadScope = Depends(scope)
    ) -> ExportProgress:
        with export_errors():
            await check_branch(body.selection.branch)
            service = await service_factory()
            return await service.export(
                ExportCommand(
                    **owner.model_dump(),
                    **body.model_dump(),
                )
            )

    @router.get("/{operation_id}", response_model=ExportProgress)
    async def progress(
        operation_id: str, owner: ThreadScope = Depends(scope)
    ) -> ExportProgress:
        with export_errors():
            service = await service_factory()
            command = await service.repository.command(operation_id, owner)
            await check_branch(command.selection.branch)
            return await service.repository.progress(operation_id, owner)

    @router.post("/{operation_id}/retry", response_model=ExportProgress)
    async def retry(
        operation_id: str, owner: ThreadScope = Depends(scope)
    ) -> ExportProgress:
        with export_errors():
            service = await service_factory()
            command = await service.repository.command(operation_id, owner)
            await check_branch(command.selection.branch)
            return await service.retry(operation_id, owner)

    return router
