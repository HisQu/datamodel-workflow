"""A running tool run's frozen inputs as files, for its own connector (`tool_runs/2`).

Authenticated by the turn's bearer, as the output uploads are: a listing in pages, file contents
in pages, and one large file on its own. Nothing outside the turn's own inputs is readable.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse

from dmw.api.problem_responses import error_response
from dmw.api.request_ids import request_id_of
from dmw.api.routes.connectors.turn_bearer import TurnBearer, admit_turn_bearer
from dmw.kernel.errors import DmwError
from dmw.threads import (
    FILE_SET_PAGE_ENTRIES,
    FileContentsPage,
    FileContentsRead,
    FileSetPage,
)


def file_set_router(path: str) -> APIRouter:
    router = APIRouter(tags=["connectors"])

    @router.get(f"{path}/{{turn_id}}/files/{{input_name}}", response_model=FileSetPage)
    async def file_set_page(
        request: Request,
        turn_id: str,
        input_name: str,
        offset: int = 0,
        limit: int = FILE_SET_PAGE_ENTRIES,
    ) -> Response:
        reader = await _reader(request, turn_id)
        if isinstance(reader, Response):
            return reader
        try:
            page = await reader.threads.file_sets.page(
                reader.turn_id, reader.connector_id, input_name, offset=offset, limit=limit
            )
        except DmwError as error:
            return _problem(request, error)
        return Response(content=page.model_dump_json(), media_type="application/json")

    @router.post(
        f"{path}/{{turn_id}}/files/{{input_name}}/contents", response_model=FileContentsPage
    )
    async def file_contents(
        request: Request, turn_id: str, input_name: str, body: FileContentsRead
    ) -> Response:
        reader = await _reader(request, turn_id)
        if isinstance(reader, Response):
            return reader
        try:
            page = await reader.threads.file_sets.contents(
                reader.turn_id, reader.connector_id, input_name, body.paths
            )
        except DmwError as error:
            return _problem(request, error)
        return Response(content=page.model_dump_json(), media_type="application/json")

    @router.get(f"{path}/{{turn_id}}/files/{{input_name}}/contents/{{file_path:path}}")
    async def file_content(
        request: Request, turn_id: str, input_name: str, file_path: str
    ) -> Response:
        reader = await _reader(request, turn_id)
        if isinstance(reader, Response):
            return reader
        try:
            size, chunks = await reader.threads.file_sets.content_stream(
                reader.turn_id, reader.connector_id, input_name, file_path
            )
        except DmwError as error:
            return _problem(request, error)
        return StreamingResponse(
            chunks,
            media_type="application/octet-stream",
            headers={"Content-Length": str(size)},
        )

    return router


async def _reader(request: Request, turn_id_text: str) -> TurnBearer | Response:
    """Admit the bearer, then ensure storage readiness."""
    reader = await admit_turn_bearer(request, turn_id_text)
    if not isinstance(reader, Response):
        await reader.threads.ensure_storage_ready()
    return reader


def _problem(request: Request, error: DmwError) -> Response:
    return error_response(error, request_id=request_id_of(request), instance=request.url.path)
