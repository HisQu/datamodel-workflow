"""Reading a request body only up to a limit, so an oversized request costs no memory."""

from __future__ import annotations

import asyncio
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from starlette.requests import Request

_STAGING_BUDGET_MULTIPLIER: Final = 2
"""Concurrent staged uploads share twice one request's cap so parallel uploads cannot fill disk."""


class _StagingBudget:
    """Process-wide byte reservation for active streamed upload temp files."""

    __slots__ = ("_reserved",)

    def __init__(self) -> None:
        self._reserved = 0

    def reserve(self, amount: int, *, maximum_total: int, setting: str, limit: int) -> None:
        if self._reserved + amount > maximum_total:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"Concurrent uploads exceed the staging limit for {setting}.",
                details={
                    "setting": setting,
                    "limit": limit,
                    "staging_limit": maximum_total,
                },
            )
        self._reserved += amount

    def release(self, amount: int) -> None:
        self._reserved = max(0, self._reserved - amount)


_UPLOAD_STAGING_BUDGET: Final = _StagingBudget()


async def bounded_body(request: Request, maximum_bytes: int) -> bytes | None:
    """The body, or `None` once it exceeds `maximum_bytes`; a larger declared
    `Content-Length` is refused before anything is read."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > maximum_bytes:
        return None
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > maximum_bytes:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


async def bounded_import_body(request: Request, maximum_bytes: int) -> bytes:
    """An import's or upload's body, up to `content.maximum_import_bytes`; beyond it,
    `content_limit_exceeded`."""
    body = await bounded_body(request, maximum_bytes)
    if body is None:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"The import exceeds the limit content.maximum_import_bytes = {maximum_bytes}.",
            details={"setting": "content.maximum_import_bytes", "limit": maximum_bytes},
        )
    return body


@asynccontextmanager
async def bounded_streamed_body(
    request: Request,
    maximum_bytes: int,
    *,
    setting: str,
    staging_budget_bytes: int | None = None,
) -> AsyncIterator[Path]:
    """Stream the request body to a temporary file on disk up to `maximum_bytes`, reserving
    capacity from the shared staging budget before opening the file and releasing it after
    cleanup. Refuses a larger declared `Content-Length` before writing."""
    declared = request.headers.get("content-length", "")
    declared_bytes = int(declared) if declared.isdigit() else None
    if declared_bytes is not None and declared_bytes > maximum_bytes:
        raise _limit_exceeded(setting, maximum_bytes)
    budget_cap = (
        staging_budget_bytes
        if staging_budget_bytes is not None
        else maximum_bytes * _STAGING_BUDGET_MULTIPLIER
    )
    reserved = declared_bytes if declared_bytes is not None else maximum_bytes
    _UPLOAD_STAGING_BUDGET.reserve(
        reserved, maximum_total=budget_cap, setting=setting, limit=maximum_bytes
    )
    path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix="dmw-upload-", suffix=".tar", delete=False) as temp:
            path = Path(temp.name)
            size = 0
            async for chunk in request.stream():
                if not chunk:
                    continue
                size += len(chunk)
                if size > maximum_bytes:
                    raise _limit_exceeded(setting, maximum_bytes)
                if size > reserved:
                    delta = size - reserved
                    _UPLOAD_STAGING_BUDGET.reserve(
                        delta, maximum_total=budget_cap, setting=setting, limit=maximum_bytes
                    )
                    reserved = size
                await finish_despite_cancellation(asyncio.to_thread(temp.write, chunk))
        if size < reserved:
            _UPLOAD_STAGING_BUDGET.release(reserved - size)
            reserved = size
        yield path
    finally:
        if path is not None:
            path.unlink(missing_ok=True)
        _UPLOAD_STAGING_BUDGET.release(reserved)


def _limit_exceeded(setting: str, maximum_bytes: int) -> DmwError:
    return DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        f"The upload exceeds the limit {setting} = {maximum_bytes}.",
        details={"setting": setting, "limit": maximum_bytes},
    )
