"""Authenticated, turn-scoped frozen source reads. No arbitrary content reads.

A source scope is read as pages of units and their texts; a source version (P-6) as pages
of its commit's tree entries and the bytes of its selected files.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from dmw.api.problem_responses import error_response
from dmw.api.request_ids import request_id_of
from dmw.api.routes.connectors.turn_bearer import TurnBearer, admit_turn_bearer
from dmw.kernel.errors import DmwError
from dmw.threads import SourceTreePage, TextPage, TextRead, UnitPage


def source_input_router(path: str) -> APIRouter:
    router = APIRouter(tags=["connectors"])

    @router.get(f"{path}/{{turn_id}}/inputs/{{input_name}}", response_model=UnitPage)
    async def source_page(
        request: Request, turn_id: str, input_name: str, offset: int = 0, limit: int = 128
    ) -> Response:
        return await _read(request, turn_id, input_name, offset=offset, limit=limit)

    @router.post(f"{path}/{{turn_id}}/inputs/{{input_name}}", response_model=TextPage)
    async def source_texts(
        request: Request, turn_id: str, input_name: str, body: TextRead
    ) -> Response:
        return await _read(request, turn_id, input_name, references=body.units)

    @router.get(f"{path}/{{turn_id}}/inputs/{{input_name}}/tree", response_model=SourceTreePage)
    async def source_tree(
        request: Request, turn_id: str, input_name: str, offset: int = 0, limit: int = 2000
    ) -> Response:
        reader = await _reader(request, turn_id)
        if isinstance(reader, Response):
            return reader
        try:
            frozen = await reader.threads.source_inputs.allowed_version(
                reader.turn_id, reader.connector_id, input_name
            )
            page = await reader.threads.source_inputs.tree_page(frozen, offset=offset, limit=limit)
            return Response(content=page.model_dump_json(), media_type="application/json")
        except DmwError as error:
            return _problem(request, error)

    @router.get(f"{path}/{{turn_id}}/inputs/{{input_name}}/blobs/{{blob}}")
    async def source_blob(request: Request, turn_id: str, input_name: str, blob: str) -> Response:
        reader = await _reader(request, turn_id)
        if isinstance(reader, Response):
            return reader
        try:
            frozen = await reader.threads.source_inputs.allowed_version(
                reader.turn_id, reader.connector_id, input_name
            )
            content = await reader.threads.source_inputs.blob(frozen, blob)
            return Response(content=content, media_type="application/octet-stream")
        except DmwError as error:
            return _problem(request, error)

    return router


async def _reader(request: Request, turn_id_text: str) -> TurnBearer | Response:
    """Admit the bearer, then ensure storage readiness."""
    reader = await admit_turn_bearer(request, turn_id_text)
    if not isinstance(reader, Response):
        await reader.threads.ensure_storage_ready()
    return reader


async def _read(  # noqa: PLR0913 - authorization context and bounded read parameters
    request: Request,
    turn_id_text: str,
    input_name: str,
    *,
    offset: int = 0,
    limit: int = 128,
    references: tuple[str, ...] | None = None,
) -> Response:
    reader = await _reader(request, turn_id_text)
    if isinstance(reader, Response):
        return reader
    sources = reader.threads.source_inputs
    try:
        scope = await sources.allowed(reader.turn_id, reader.connector_id, input_name)
        value = (
            await sources.page(scope, offset=offset, limit=limit)
            if references is None
            else await sources.texts(scope, references)
        )
        return Response(content=value.model_dump_json(), media_type="application/json")
    except DmwError as error:
        return _problem(request, error)


def _problem(request: Request, error: DmwError) -> Response:
    return error_response(error, request_id=request_id_of(request), instance=request.url.path)
