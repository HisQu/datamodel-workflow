"""Every error leaves the API here, as `application/problem+json` (NFR-5).

Two paths lead in, and both end in `error_response`, which logs the error and serialises it:
- `DmwError` and unknown exceptions propagate out of FastAPI to `RequestContextMiddleware`.
- FastAPI's own request validation errors and Starlette's routing errors (404, 405, 400)
  are caught by the handlers registered in `register_framework_error_handlers`, converted
  to `DmwError`, and passed on.
"""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import TYPE_CHECKING, Final

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from dmw.api.request_ids import request_id_of
from dmw.kernel.errors import (
    INTERNAL_ERROR_MESSAGE,
    DmwError,
    ErrorCode,
)
from dmw.kernel.problem_details import ProblemDetails, problem_details_for
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fastapi import FastAPI, Request
    from pydantic import JsonValue

    from dmw.kernel.ids import RequestId

PROBLEM_JSON_MEDIA_TYPE: Final = "application/problem+json"

_FRAMEWORK_HTTP_STATUS_ERRORS: Final[Mapping[int, tuple[ErrorCode, str]]] = {
    HTTPStatus.NOT_FOUND: (ErrorCode.ROUTE_NOT_FOUND, "No route matches this path."),
    HTTPStatus.METHOD_NOT_ALLOWED: (
        ErrorCode.METHOD_NOT_ALLOWED,
        "This route does not accept this HTTP method.",
    ),
    HTTPStatus.BAD_REQUEST: (ErrorCode.MALFORMED_REQUEST, "The request is malformed."),
}
"""The HTTP errors that FastAPI and Starlette raise themselves, and their DMW codes."""

_logger: Final = logging.getLogger(__name__)


def error_response(
    error: DmwError,
    *,
    request_id: RequestId,
    instance: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Log `error` and return it as problem details."""
    _log_error(error, instance=instance)
    problem = problem_details_for(error, request_id=request_id, instance=instance)
    return JSONResponse(
        content=problem.model_dump(mode="json", by_alias=True),
        status_code=problem.status,
        headers=headers,
        media_type=PROBLEM_JSON_MEDIA_TYPE,
    )


def problem_response_documentation(description: str) -> dict[str, object]:
    """OpenAPI documentation of a problem details response, for a route's `responses`."""
    return {
        "model": ProblemDetails,
        "description": description,
        "content": {PROBLEM_JSON_MEDIA_TYPE: {}},
    }


def storage_low_documentation() -> dict[str, object]:
    """The 507 a route answers below the data volume's floor (accounts.md SU-1)."""
    return problem_response_documentation(
        "`storage_low`: the server's disk is below the floor it keeps free."
    )


def register_framework_error_handlers(application: FastAPI) -> None:
    application.add_exception_handler(RequestValidationError, _handle_request_validation_error)
    application.add_exception_handler(StarletteHTTPException, _handle_framework_http_exception)


def _log_error(error: DmwError, *, instance: str) -> None:
    fields = log_fields(
        error_code=error.code.identifier,
        status=error.code.http_status.value,
        path=instance,
        error_details=dict(error.details),
    )
    if error.code.http_status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        # The traceback includes the cause chain, so an unknown exception is never lost.
        _logger.error("Request failed: %s", error.message, exc_info=error, extra=fields)
    else:
        _logger.info("Request rejected: %s", error.message, extra=fields)


async def _handle_request_validation_error(request: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, RequestValidationError):
        raise error
    problems: list[JsonValue] = [
        {
            "location": [str(part) for part in validation_problem["loc"]],
            "problem": str(validation_problem["msg"]),
            "type": str(validation_problem["type"]),
        }
        for validation_problem in error.errors()
    ]
    dmw_error = DmwError(
        ErrorCode.REQUEST_VALIDATION_FAILED,
        "The request does not match the API contract.",
        details={"problems": problems},
        cause=error,
    )
    return error_response(dmw_error, request_id=request_id_of(request), instance=request.url.path)


async def _handle_framework_http_exception(request: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, StarletteHTTPException):
        raise error
    known_error = _FRAMEWORK_HTTP_STATUS_ERRORS.get(error.status_code)
    if known_error is None:
        # A framework status DMW has no code for yet: report it loudly as internal, so the
        # gap is seen and a code is added, rather than inventing a meaning here.
        dmw_error = DmwError(
            ErrorCode.INTERNAL_ERROR,
            INTERNAL_ERROR_MESSAGE,
            details={"unmapped_http_status": error.status_code},
            cause=error,
        )
    else:
        code, message = known_error
        dmw_error = DmwError(code, message, cause=error)
    return error_response(
        dmw_error,
        request_id=request_id_of(request),
        instance=request.url.path,
        headers=error.headers,
    )
