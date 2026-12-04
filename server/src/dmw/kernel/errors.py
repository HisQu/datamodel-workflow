"""The one error model of DMW (NFR-5, architecture §7).

Every failure is a `DmwError` with a stable code from `ErrorCode` (the registry in
`dmw.kernel.error_codes`), a human message, structured details and an optional cause. Every
surface (HTTP now; WebSocket and MCP later) returns it in the same shape: RFC 9457 problem
details (`ProblemDetails`).

Rules:
- Raise `DmwError`, never a bare `ValueError` or `Exception`, for failures DMW knows about.
- The message and details are shown to API clients. Never put secrets, prompt bodies or
  personal data in them. Internal facts belong in the cause, which is only logged.
- An exception DMW does not know about becomes `ErrorCode.INTERNAL_ERROR` through
  `to_dmw_error`. It keeps the original as its cause, so the traceback is logged.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, override

from dmw.kernel.error_codes import ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

# `ErrorCode` is re-exported: the registry lives in error_codes.py.
__all__ = ["INTERNAL_ERROR_MESSAGE", "DmwError", "ErrorCode", "to_dmw_error"]

INTERNAL_ERROR_MESSAGE: Final = (
    "An unexpected error occurred. Quote the request ID when reporting it."
)


class DmwError(Exception):
    """The one DMW error type. Subclasses may add typed attributes but keep this shape."""

    code: Final[ErrorCode]
    message: Final[str]
    details: Final[Mapping[str, JsonValue]]

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        details: Mapping[str, JsonValue] | None = None,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = MappingProxyType(dict(details) if details is not None else {})
        if cause is not None:
            self.__cause__ = cause

    @property
    def cause(self) -> BaseException | None:
        return self.__cause__

    @override
    def __str__(self) -> str:
        return f"[{self.code.identifier}] {self.message}"


def to_dmw_error(error: BaseException) -> DmwError:
    """Return `error` itself if it is a `DmwError`; otherwise an internal error caused by it.

    The original exception is kept as the cause, never discarded.
    """
    if isinstance(error, DmwError):
        return error
    return DmwError(ErrorCode.INTERNAL_ERROR, INTERNAL_ERROR_MESSAGE, cause=error)
