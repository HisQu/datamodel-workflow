"""Authenticated, turn-scoped frozen source pages. No arbitrary content reads."""

from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter, Request, Response

from dmw.api.problem_responses import error_response
from dmw.api.request_ids import request_id_of
from dmw.api.resources import resources_of
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId
from dmw.threads import TextPage, TextRead, UnitPage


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

    return router


async def _read(  # noqa: PLR0913 - authorization context and bounded read parameters
    request: Request,
    turn_id_text: str,
    input_name: str,
    *,
    offset: int = 0,
    limit: int = 128,
    references: tuple[str, ...] | None = None,
) -> Response:
    threads = resources_of(request).threads
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    grant = (
        await threads.tool_upload_tokens.authenticate(token.strip())
        if scheme.lower() == "bearer" and token.strip()
        else None
    )
    try:
        turn_id = TurnId.parse(turn_id_text)
    except DmwError:
        turn_id = None
    if grant is None or turn_id is None or grant.turn_id != turn_id:
        return Response(
            status_code=HTTPStatus.UNAUTHORIZED,
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        )
    try:
        await threads.ensure_storage_ready()
        scope = await threads.source_inputs.allowed(turn_id, grant.connector_id, input_name)
        value = (
            await threads.source_inputs.page(scope, offset=offset, limit=limit)
            if references is None
            else await threads.source_inputs.texts(scope, references)
        )
        return Response(content=value.model_dump_json(), media_type="application/json")
    except DmwError as error:
        return error_response(error, request_id=request_id_of(request), instance=request.url.path)
