"""Per-request context: request ID, log binding, request log line and the last-resort
error boundary."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Final

from starlette.datastructures import MutableHeaders

from dmw.api.problem_responses import error_response
from dmw.api.request_ids import REQUEST_ID_HEADER, REQUEST_ID_STATE_KEY
from dmw.kernel.errors import to_dmw_error
from dmw.kernel.ids import RequestId
from dmw.kernel.structured_logging import bound_request_id, log_fields

if TYPE_CHECKING:
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

_logger: Final = logging.getLogger(__name__)


class RequestContextMiddleware:
    """Outermost DMW middleware for HTTP requests.

    - Gives each request a fresh `RequestId`, stores it in the request state, binds it to
      every log line and returns it in the `X-Request-ID` response header. Incoming
      `X-Request-ID` headers are ignored, so a client cannot inject log values.
    - Turns any exception that escapes the application into problem details: a `DmwError`
      keeps its code, anything else becomes a 500 `internal_error`, logged with traceback.
      If the response had already started, it is logged and re-raised, since it can no
      longer be replaced.
    - Writes one log line per request: method, path (never the query), status, duration.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            # Lifespan messages belong to no request. A WebSocket gets no request line: the
            # browser's logs its refused handshakes (`routes/threads/live_socket.py`).
            await self._app(scope, receive, send)
            return

        request_id = RequestId.generate()
        scope.setdefault("state", {})[REQUEST_ID_STATE_KEY] = request_id
        path: str = scope["path"]
        response_status: int | None = None
        started_at = time.perf_counter()

        async def send_with_request_id(message: Message) -> None:
            nonlocal response_status
            if message["type"] == "http.response.start":
                response_status = message["status"]
                MutableHeaders(scope=message).append(REQUEST_ID_HEADER, str(request_id))
            await send(message)

        with bound_request_id(request_id):
            try:
                await self._app(scope, receive, send_with_request_id)
            except Exception as error:
                if response_status is not None:
                    _logger.exception(
                        "Request failed after its response started",
                        extra=log_fields(path=path, status=response_status),
                    )
                    raise
                response = error_response(to_dmw_error(error), request_id=request_id, instance=path)
                await response(scope, receive, send_with_request_id)
            finally:
                _logger.info(
                    "Request completed",
                    extra=log_fields(
                        method=scope["method"],
                        path=path,
                        status=response_status,
                        duration_milliseconds=round((time.perf_counter() - started_at) * 1000, 3),
                    ),
                )
