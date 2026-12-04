"""Where a request's ID lives: the request state and the response header."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import RequestId

if TYPE_CHECKING:
    from fastapi import Request

REQUEST_ID_HEADER: Final = "X-Request-ID"
REQUEST_ID_STATE_KEY: Final = "request_id"


def request_id_of(request: Request) -> RequestId:
    """The ID `RequestContextMiddleware` gave this request."""
    request_id: object = getattr(request.state, REQUEST_ID_STATE_KEY, None)
    if not isinstance(request_id, RequestId):
        raise DmwError(
            ErrorCode.INTERNAL_ERROR,
            "The request has no request ID; the request context middleware is not installed.",
        )
    return request_id
