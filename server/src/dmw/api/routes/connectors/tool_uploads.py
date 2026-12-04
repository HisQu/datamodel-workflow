"""Uploads of large tool outputs by a connector (processes.md P-7; schema/README-tool-runs.md).

    PUT <threads.tools.upload_path>/<turn id>/<output>
    Authorization: Bearer <the turn's upload token from turn.start>

The body is the output's file, such as a corpus import's JSON Lines. The answer names it by
SHA-256; the connector puts that into the output's value and then reports the turn. The
token is the only credential: it is good for one turn on one connector and is revoked once
the turn's result is recorded. The path is configured in full, like the MCP endpoint's,
because module C hands the URL to connectors.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from dmw.api.problem_responses import error_response
from dmw.api.request_ids import request_id_of
from dmw.api.routes.connectors.turn_bearer import admit_turn_bearer
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

_OUTPUT_NAME_CHARACTERS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789_")


def tool_upload_router(path: str) -> APIRouter:
    router = APIRouter(tags=["connectors"], include_in_schema=False)

    @router.put(f"{path}/{{turn_id}}/{{output}}")
    async def upload_tool_output(turn_id: str, output: str, request: Request) -> Response:
        return await _upload(request, turn_id, output)

    return router


async def _upload(request: Request, turn_id_text: str, output: str) -> Response:
    context = await admit_turn_bearer(request, turn_id_text)
    if isinstance(context, Response):
        return context
    threads, turn_id, connector_id = context
    if not output or not set(output) <= _OUTPUT_NAME_CHARACTERS:
        error = DmwError(
            ErrorCode.INVALID_VALUE,
            "An output name is lowercase letters, digits and underscores.",
            details={"field": "output"},
        )
        return error_response(error, request_id=request_id_of(request), instance=request.url.path)
    try:
        await threads.ensure_storage_ready()
        stored = await threads.tool_uploads.receive(
            turn_id=turn_id,
            connector_id=connector_id,
            output=output,
            chunks=_chunks(request),
        )
    except DmwError as error:
        return error_response(error, request_id=request_id_of(request), instance=request.url.path)
    return JSONResponse({"sha256": stored.sha256, "size_bytes": stored.size_bytes})


async def _chunks(request: Request) -> AsyncIterator[bytes]:
    async for chunk in request.stream():
        if chunk:
            yield chunk
