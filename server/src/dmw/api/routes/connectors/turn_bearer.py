"""HTTP admission for a connector's turn-scoped bearer."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, NamedTuple

from fastapi import Request, Response

from dmw.api.resources import resources_of
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId

if TYPE_CHECKING:
    from dmw.kernel.ids import ConnectorId
    from dmw.threads import ThreadsModule


class TurnBearer(NamedTuple):
    """The authenticated connector and turn admitted for this request."""

    threads: ThreadsModule
    turn_id: TurnId
    connector_id: ConnectorId


async def admit_turn_bearer(request: Request, turn_id_text: str) -> TurnBearer | Response:
    """Check bearer syntax, token authentication, turn syntax and grant/path turn equality.

    Return the admitted context or a `401`. Storage readiness and operation permissions
    stay with the caller.
    """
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
    return TurnBearer(threads, turn_id, grant.connector_id)
